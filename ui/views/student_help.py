import streamlit as st

import uikit as ui

ui.topbar("Help", "How this assistant works", (st.session_state.get("student_name") or "Student"))
st.markdown("""
**How it works**
1. You describe what you need in plain language.
2. An AI drafts the steps. It is only a proposal.
3. A fixed rule checker verifies the draft against the college's written rules. If a rule is broken, the AI must fix it.
4. You see the steps only after they pass every check. If they cannot be verified, an officer reviews your request.

**What the labels mean**
- **Verified**: the draft passed all rule checks.
- **Referred**: the system could not verify it, so an officer will look at it.
- **Approved by officer**: an officer released it manually. It did not pass the automatic checks.
- **Resolved**: an officer handled it directly.
""")
