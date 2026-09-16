# Name
series-summarizer

# Goal
Turn messy notes into a clean three-paragraph summary without adding facts.

# Users
- Anyone who pastes raw notes and wants a readable summary

# Inputs
- notes (string, required): raw notes to summarize

# Outputs
- summary (string, required): three-paragraph summary grounded in the notes

# Agents
- intake: clean and structure the notes
- writer: draft the summary from the structured notes
- formatter: shape the draft into exactly three paragraphs

# Tools
- none

# Flow
1. intake
2. writer
3. formatter

# Approvals
- none

# Hard limits
- max_steps: 12
- max_loops: 1
- tool_allowlist: none

# Done when
- Summary has exactly three paragraphs
- No new facts were invented beyond the notes
