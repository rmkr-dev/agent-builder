"""Small graph runner: series, parallel join, loops, supervisor, router, gates, nested.

No third-party workflow framework. Tests drive it with scripted adapters, never a live model.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from . import schema
from .adapters import Adapters
from .errors import BudgetExceeded, GuardrailError, HumanRejected, ToolNotGranted
from .models import NODE_KINDS, RunResult
from .traces import TraceLog


def _copy(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_copy(v) for v in value]
    return value


def _lookup(state: dict[str, Any], path: str | None) -> Any:
    if not path:
        return None
    cur: Any = state
    for part in str(path).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _truthy(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "fail"}
    return bool(value)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {"value": value}


def agent_tool_grants(spec: dict[str, Any], agent_name: str) -> list[str]:
    grants: set[str] = set()
    for agent in spec.get("agents") or []:
        if isinstance(agent, dict) and agent.get("name") == agent_name:
            for tool in agent.get("tools") or []:
                grants.add(str(tool))
    for tool in spec.get("tools") or []:
        if not isinstance(tool, dict):
            continue
        named = str(tool.get("name") or "")
        granted_to = [str(x) for x in (tool.get("grants") or [])]
        if agent_name in granted_to and named:
            grants.add(named)
    allow = [str(x) for x in (spec.get("hard_limits") or {}).get("tool_allowlist") or [] if str(x)]
    if allow:
        grants &= set(allow)
    return sorted(grants)


class GraphRunner:
    def run(
        self,
        spec: dict[str, Any],
        inputs: dict[str, Any],
        adapters: Adapters,
        *,
        raise_on_error: bool = True,
    ) -> RunResult:
        spec = _copy(spec)
        traces = TraceLog()
        limits = spec.get("hard_limits") or {}
        ctx = _RunCtx(
            spec=spec,
            adapters=adapters,
            traces=traces,
            max_steps=int(limits.get("max_steps") or 50),
            max_loops=int(limits.get("max_loops") or 5),
            allowlist=[str(x) for x in (limits.get("tool_allowlist") or []) if str(x) and str(x).lower() != "none"],
            state={"inputs": dict(inputs), "outputs": {}, "memory": {}, "nodes": {}},
            counters={"steps": 0},
        )
        try:
            schema.check_inputs(spec, inputs)
            flow = spec.get("flow") or {}
            start = flow.get("start")
            if not start:
                raise GuardrailError("flow.start is required")
            result = self._exec(str(start), ctx, follow_next=True)
            output = self._collect_output(spec, ctx.state, result)
            schema.check_outputs(spec, output)
            ctx.state["outputs"] = output if isinstance(output, dict) else {"value": output}
            traces.record(ctx.step_count, "_run", "run", "complete", {"ok": True})
            return RunResult(ok=True, output=output, state=ctx.state, traces=traces.events)
        except Exception as exc:
            traces.record(ctx.step_count, "_run", "run", "fail", {"error": str(exc), "type": type(exc).__name__})
            if raise_on_error:
                raise
            return RunResult(ok=False, output=None, state=ctx.state, traces=traces.events, error=str(exc))

    def _collect_output(self, spec: dict[str, Any], state: dict[str, Any], last: Any) -> Any:
        fields = [f.get("name") for f in (spec.get("outputs") or []) if isinstance(f, dict) and f.get("name")]
        if isinstance(last, dict) and "output" in last and not fields:
            return last["output"]
        if isinstance(last, dict) and fields:
            if all(name in last for name in fields):
                return {name: last[name] for name in fields}
            inner = last.get("output")
            if isinstance(inner, dict) and all(name in inner for name in fields):
                return {name: inner[name] for name in fields}
            if len(fields) == 1 and "output" in last:
                return {fields[0]: last["output"]}
        if len(fields) == 1:
            return {fields[0]: last.get("output") if isinstance(last, dict) else last}
        return last

    def _exec(self, node_id: str, ctx: _RunCtx, *, follow_next: bool) -> Any:
        node = ctx.node(node_id)
        kind = str(node.get("kind") or "task")
        if kind not in NODE_KINDS:
            raise GuardrailError(f"{node_id}: unknown kind {kind!r}")
        step = ctx.next_step()
        ctx.traces.record(step, node_id, kind, "enter", {"follow_next": follow_next})
        handlers = {
            "task": self._task,
            "parallel": self._parallel,
            "loop": self._loop,
            "supervisor": self._supervisor,
            "router": self._router,
            "human_gate": self._human_gate,
            "nested": self._nested,
            "critic": self._critic,
        }
        try:
            result = handlers[kind](node_id, node, ctx)
        except Exception as exc:
            ctx.traces.record(ctx.step_count, node_id, kind, "fail", {"error": str(exc)})
            on_fail = node.get("on_fail")
            if on_fail and on_fail != "fail" and kind != "human_gate":
                ctx.traces.record(ctx.step_count, node_id, kind, "route", {"on_fail": on_fail})
                return self._exec(str(on_fail), ctx, follow_next=True)
            raise
        skip_next = isinstance(result, dict) and result.pop("_skip_next", False)
        ctx.state["nodes"][node_id] = result
        ctx.traces.record(ctx.step_count, node_id, kind, "exit", {"ok": True})
        nxt = node.get("next")
        if follow_next and nxt and not skip_next:
            return self._exec(str(nxt), ctx, follow_next=True)
        return result

    def _invoke_agent(self, node_id: str, agent_name: str, payload: dict[str, Any], ctx: _RunCtx) -> dict[str, Any]:
        job = ""
        for agent in ctx.spec.get("agents") or []:
            if isinstance(agent, dict) and agent.get("name") == agent_name:
                job = str(agent.get("job") or "")
                break
        tools = agent_tool_grants(ctx.spec, agent_name)
        result = ctx.adapters.agents.invoke(
            agent=agent_name,
            job=job,
            payload=payload,
            tools=tools,
            state=ctx.state,
        )
        if not isinstance(result, dict):
            result = {"output": result}
        for call in result.get("tool_calls") or []:
            name = str(call.get("name") or "")
            ctx.traces.record(ctx.step_count, node_id, "task", "tool", {"tool": name, "agent": agent_name})
            if name not in tools:
                raise ToolNotGranted(f"{agent_name} is not granted tool {name!r}")
            if ctx.allowlist and name not in ctx.allowlist:
                raise ToolNotGranted(f"tool {name!r} is outside hard_limits.tool_allowlist")
            tool_result = ctx.adapters.tools.call(name=name, payload=_as_dict(call.get("payload") or {}))
            result.setdefault("tool_results", []).append({"name": name, "result": tool_result})
        return result

    def _task(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        agent_name = str(node.get("agent") or node_id)
        payload = {
            "node": node_id,
            "inputs": ctx.state["inputs"],
            "memory": ctx.state["memory"],
            "nodes": {k: _copy(v) for k, v in ctx.state["nodes"].items()},
        }
        return self._invoke_agent(node_id, agent_name, payload, ctx)

    def _parallel(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        branches = [str(b) for b in (node.get("branches") or node.get("children") or [])]
        if len(branches) < 2:
            raise GuardrailError(f"{node_id}: parallel needs at least two branches")
        join = str(node.get("join") or "all")
        results: dict[str, Any] = {}
        errors: dict[str, str] = {}

        def run_branch(branch_id: str) -> tuple[str, Any]:
            return branch_id, self._exec(branch_id, ctx, follow_next=False)

        with ThreadPoolExecutor(max_workers=len(branches)) as pool:
            futs = {pool.submit(run_branch, branch): branch for branch in branches}
            for fut in as_completed(futs):
                branch = futs[fut]
                try:
                    _, value = fut.result()
                    results[branch] = value
                except Exception as exc:  # noqa: BLE001 — branch isolation
                    errors[branch] = str(exc)
        ctx.traces.record(
            ctx.step_count,
            node_id,
            "parallel",
            "join",
            {"join": join, "ok": sorted(results), "errors": errors},
        )
        if join == "all":
            if errors:
                raise GuardrailError(f"{node_id}: branch failed: {errors}")
            if set(results) != set(branches):
                raise GuardrailError(f"{node_id}: join incomplete")
        elif join == "any":
            if not results:
                raise GuardrailError(f"{node_id}: join any produced no success")
        else:
            raise GuardrailError(f"{node_id}: unknown join {join!r}")
        return {"branches": results, "errors": errors, "join": join}

    def _loop(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        body = node.get("body")
        if isinstance(body, list):
            body_ids = [str(x) for x in body]
        elif body:
            body_ids = [str(body)]
        else:
            raise GuardrailError(f"{node_id}: loop.body is required")
        max_iters = min(int(node.get("max_iters") or ctx.max_loops), ctx.max_loops)
        if max_iters < 1:
            raise GuardrailError(f"{node_id}: loop must be bounded")
        until = node.get("until")
        last: Any = None
        for i in range(max_iters):
            ctx.bump_loop(node_id, max_iters)
            ctx.traces.record(ctx.step_count, node_id, "loop", "retry", {"iter": i + 1, "max": max_iters})
            for body_id in body_ids:
                last = self._exec(body_id, ctx, follow_next=False)
            if until and _truthy(_lookup(ctx.state, str(until))):
                break
            if until is None and isinstance(last, dict) and last.get("halt"):
                break
        else:
            if until and node.get("require_until") and not _truthy(_lookup(ctx.state, str(until))):
                raise BudgetExceeded(f"{node_id}: loop condition never met")
        return last

    def _supervisor(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        supervisor = str(node.get("agent") or node_id)
        workers = [str(w) for w in (node.get("workers") or [])]
        if not workers:
            raise GuardrailError(f"{node_id}: supervisor.workers is required")
        max_dispatch = min(int(node.get("max_dispatch") or ctx.max_loops), ctx.max_loops)
        history: list[Any] = []
        for i in range(max_dispatch):
            ctx.bump_loop(f"{node_id}:dispatch", max_dispatch)
            plan = self._invoke_agent(
                node_id,
                supervisor,
                {"workers": workers, "history": history, "inputs": ctx.state["inputs"]},
                ctx,
            )
            if plan.get("halt"):
                ctx.traces.record(ctx.step_count, node_id, "supervisor", "exit", {"halt": True, "iter": i + 1})
                return {"history": history, "final": plan}
            worker = str(plan.get("worker") or "")
            if worker not in workers:
                raise GuardrailError(f"{node_id}: supervisor picked unknown worker {worker!r}")
            ctx.traces.record(ctx.step_count, node_id, "supervisor", "route", {"worker": worker, "iter": i + 1})
            if worker in ctx.flow_nodes:
                work = self._exec(worker, ctx, follow_next=False)
            else:
                work = self._invoke_agent(worker, worker, _as_dict(plan.get("payload") or plan), ctx)
            history.append({"worker": worker, "result": work})
        if node.get("require_halt"):
            raise BudgetExceeded(f"{node_id}: supervisor never halted")
        return {"history": history, "final": None}

    def _router(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        routes = {str(k): str(v) for k, v in (node.get("routes") or {}).items()}
        if not routes:
            raise GuardrailError(f"{node_id}: router.routes is required")
        if node.get("agent"):
            decision = self._invoke_agent(node_id, str(node["agent"]), {"inputs": ctx.state["inputs"]}, ctx)
            key = str(decision.get("route") or decision.get("output") or "")
            payload = decision
        elif node.get("state_key"):
            key = str(_lookup(ctx.state, str(node["state_key"])) or "")
            payload = {"key": key}
        else:
            raise GuardrailError(f"{node_id}: router needs agent or state_key")
        dest = routes.get(key) or routes.get("default")
        ctx.traces.record(ctx.step_count, node_id, "router", "route", {"key": key, "dest": dest})
        if not dest:
            raise GuardrailError(f"{node_id}: no route for {key!r}")
        followed = self._exec(dest, ctx, follow_next=True)
        return {
            "route": key,
            "dest": dest,
            "result": followed,
            "decision": payload,
            "_skip_next": True,
        }

    def _human_gate(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        prompt = str(node.get("prompt") or "Approve this step?")
        payload = {"nodes": _copy(ctx.state["nodes"]), "inputs": ctx.state["inputs"]}
        decision = ctx.adapters.human.gate(node_id=node_id, prompt=prompt, payload=payload)
        approved = bool(decision.get("approved"))
        ctx.traces.record(
            ctx.step_count,
            node_id,
            "human_gate",
            "approve" if approved else "reject",
            {"comment": decision.get("comment"), "prompt": prompt},
        )
        if approved:
            return decision
        on_reject = node.get("on_reject") or "fail"
        if on_reject == "fail":
            raise HumanRejected(f"{node_id}: human rejected the gate")
        diverted = self._exec(str(on_reject), ctx, follow_next=True)
        if isinstance(diverted, dict):
            diverted = dict(diverted)
            diverted["_skip_next"] = True
            return diverted
        return {"output": diverted, "_skip_next": True}

    def _nested(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        nested_spec = node.get("spec")
        if not isinstance(nested_spec, dict):
            raise GuardrailError(f"{node_id}: nested.spec must be an inline spec object")
        raw = _lookup(ctx.state, str(node.get("input_from") or "inputs"))
        nested_inputs = raw if isinstance(raw, dict) else {"value": raw}
        inner_ctx = ctx.child(nested_spec)
        start = (nested_spec.get("flow") or {}).get("start")
        if not start:
            raise GuardrailError(f"{node_id}: nested spec missing flow.start")
        schema.check_inputs(nested_spec, nested_inputs)
        inner_ctx.state["inputs"] = dict(nested_inputs)
        result = self._exec(str(start), inner_ctx, follow_next=True)
        output = self._collect_output(nested_spec, inner_ctx.state, result)
        as_key = str(node.get("output_as") or node_id)
        ctx.state["memory"][as_key] = output
        return output

    def _critic(self, node_id: str, node: dict[str, Any], ctx: _RunCtx) -> Any:
        agent_name = str(node.get("agent") or node_id)
        max_iters = min(int(node.get("max_iters") or ctx.max_loops), ctx.max_loops)
        if max_iters < 1:
            raise GuardrailError(f"{node_id}: critic loop must be bounded")
        count = ctx.bump_loop(f"critic:{node_id}", max_iters)
        verdict = self._invoke_agent(
            node_id,
            agent_name,
            {"nodes": _copy(ctx.state["nodes"]), "inputs": ctx.state["inputs"], "iter": count},
            ctx,
        )
        passed = bool(
            verdict.get("pass")
            or verdict.get("passed")
            or (
                isinstance(verdict.get("score"), (int, float))
                and float(verdict["score"]) >= float(verdict.get("threshold") or 4)
            )
        )
        ctx.traces.record(
            ctx.step_count,
            node_id,
            "critic",
            "exit" if passed else "retry",
            {"pass": passed, "iter": count, "max": max_iters, "score": verdict.get("score")},
        )
        if passed:
            return verdict
        if count >= max_iters:
            raise BudgetExceeded(f"{node_id}: critic exhausted {max_iters} iterations")
        retry = node.get("retry")
        if not retry:
            raise GuardrailError(f"{node_id}: critic failed with no retry target")
        retried = self._exec(str(retry), ctx, follow_next=True)
        # Retry walks the original chain, including a later critic visit that
        # follows next. This failed visit must not follow next a second time.
        if isinstance(retried, dict):
            retried = dict(retried)
            retried["_skip_next"] = True
            return retried
        return {"output": retried, "_skip_next": True}


class _RunCtx:
    def __init__(
        self,
        *,
        spec: dict[str, Any],
        adapters: Adapters,
        traces: TraceLog,
        max_steps: int,
        max_loops: int,
        allowlist: list[str],
        state: dict[str, Any],
        counters: dict[str, int] | None = None,
        loops: dict[str, int] | None = None,
        lock: threading.Lock | None = None,
    ) -> None:
        self.spec = spec
        self.adapters = adapters
        self.traces = traces
        self.max_steps = max_steps
        self.max_loops = max_loops
        self.allowlist = allowlist
        self.state = state
        self.counters = counters if counters is not None else {"steps": 0}
        self.loops = loops if loops is not None else {}
        self.lock = lock or threading.Lock()

    @property
    def step_count(self) -> int:
        return int(self.counters.get("steps") or 0)

    @property
    def flow_nodes(self) -> dict[str, Any]:
        return (self.spec.get("flow") or {}).get("nodes") or {}

    def node(self, node_id: str) -> dict[str, Any]:
        node = self.flow_nodes.get(node_id)
        if not isinstance(node, dict):
            raise GuardrailError(f"unknown node {node_id!r}")
        return node

    def next_step(self) -> int:
        with self.lock:
            self.counters["steps"] = int(self.counters.get("steps") or 0) + 1
            if self.counters["steps"] > self.max_steps:
                raise BudgetExceeded(f"max_steps {self.max_steps} exceeded")
            return self.counters["steps"]

    def bump_loop(self, key: str, ceiling: int) -> int:
        with self.lock:
            self.loops[key] = self.loops.get(key, 0) + 1
            if self.loops[key] > ceiling:
                raise BudgetExceeded(f"{key}: exceeded {ceiling}")
            return self.loops[key]

    def child(self, spec: dict[str, Any]) -> _RunCtx:
        return _RunCtx(
            spec=spec,
            adapters=self.adapters,
            traces=self.traces,
            max_steps=self.max_steps,
            max_loops=self.max_loops,
            allowlist=self.allowlist,
            state={"inputs": {}, "outputs": {}, "memory": {}, "nodes": {}},
            counters=self.counters,
            loops=self.loops,
            lock=self.lock,
        )
