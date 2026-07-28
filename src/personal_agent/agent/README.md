# Agent Layer

This layer owns one turn: bounded role-preserving history, the main-model tool loop, progressive observations, server-enforced budgets, and trace events. `gpt-5.6-sol` may answer directly or call any request-allowed registered tool, then receives matching observations in the same transcript. It does not know provider SDK details or permit model-selected imports.
