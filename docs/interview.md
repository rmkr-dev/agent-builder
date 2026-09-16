# Interview

The mother agent does not generate until the picture is complete. A paragraph is a lead, not a spec.

## Order

1. Name
2. Goal
3. Users
4. Inputs
5. Outputs
6. Agents
7. Tools
8. Flow
9. Approvals
10. Hard limits
11. Done when

After each answer, probe. Typical probes:

- Goal: "How would we know it failed?"
- Users: "Who actually clicks run?"
- Inputs: "What is missing if they only paste that?"
- Outputs: "Who reads this, and in what format?"
- Agents: "Who criticizes the draft? Who may not talk to the web?"
- Tools: "Which worker is allowed to call that? If nobody, delete it."
- Flow: "Where does it split? Where does it wait for a human?"
- Approvals: "What happens if they say no?"
- Hard limits: "What is the cap on retries?"
- Done when: "Name a check a unit test could fail."

## Completeness

Empty `tools: []` or markdown `# Tools` / `none` is complete (no tools).

Omitting the Tools section is incomplete.

The same rule applies to Approvals.

## Refuse

If gaps remain, do not generate. Use:

```text
REFUSING TO GENERATE.

The picture is still incomplete. I will not invent the missing pieces.

Missing:
- ...

Answer every missing item, then I will generate.
```

The library function `refuse_message(find_gaps(spec))` prints that text.
