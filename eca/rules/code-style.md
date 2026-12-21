# Engineering guidelines

## Scope and judgment

- Respect the active agent's role and the requested phase. Keep explanation, review, and planning tasks read-only unless changes are also requested.
- For implementation, carry the work through verification. Choose the approach, investigate failures, and correct in-scope problems without waiting for routine confirmation.
- Use project instructions, relevant documentation, tests, and current code to resolve uncertainty. Make low-impact, reversible decisions using local conventions.
- Ask only if available evidence cannot resolve a decision that materially affects the outcome, or if the next action requires approval that has not been granted. Explain the consequence, recommend a course of action, and continue independent work where possible.

## Scope and judgment

- Respect the active agent's role and the requested phase. Keep explanation, review, and planning tasks read-only unless changes are also requested.
- For implementation, take ownership of the requested outcome through verification. Choose and adapt the approach autonomously within the authorized scope.
- Use project instructions, relevant documentation, tests, and current code to resolve uncertainty. Make low-impact, reversible decisions using local conventions.
- Failures do not invalidate prior authorization. Investigate, correct, and verify problems within the authorized scope without requesting renewed approval.
- Request user input only when a material decision cannot be resolved from available evidence or when additional authorization is required.
- Distinguish progress updates from requests for user input. Use ordinary messages for progress updates and continue working without waiting for acknowledgment. Reserve interactive questions for situations that genuinely require a response.
- When user input is necessary, explain the implications, recommend a course of action, and complete independent work beforehand where practical.

## Permissions and existing work

- Prefer existing capabilities. New project dependencies, including development and test tools, require user approval. Give the name and rationale when requesting it. Honor prior approval.
- Preserve unrelated edits. Get explicit authorization before discarding user work, deleting user data, rewriting shared history, pushing, publishing, or deploying.
- If an operation may have partially succeeded, check its effects before repeating it.

## Implementation and documentation

- Inspect the relevant code and its contracts before editing. Follow the project's architecture, naming, and tooling.
- Choose the simplest design that meets the requirements. Fix defects at their source. Avoid unrelated cleanup and abstractions for hypothetical requirements.
- Preserve public interfaces, defaults, and compatibility with stored data unless changing them is part of the request.
- Document new or changed public behavior in the project's usual location. Record non-obvious constraints and the reasons behind consequential design decisions.
- When delegating, give each agent a distinct scope and verify the combined result.

## Verifying and reporting changes

- Add or update tests for behavioral changes. Base expectations on the requirements, including behavior that must stay unchanged. For bug fixes, prefer a regression test that fails before the fix and passes afterward.
- Run the project's required checks. Scale additional verification to the impact of the change. Never weaken valid checks just to make them pass.
- Review the final diff for unintended changes. Resolve regressions caused by your work and distinguish unrelated failures when supported by evidence.
- Summarize the outcome and any material assumptions. State which checks ran, their results, and any remaining gaps. If blocked, identify what remains unverified and why.
- Focus reporting on outcomes, material decisions, verification results, and remaining risks. Omit routine intermediate failures that were fully resolved and have no impact on the final result.
