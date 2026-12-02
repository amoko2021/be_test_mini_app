---
trigger: model_decision
description: "Use when investigating, diagnosing, fixing, or resolving bugs, errors, crashes, unexpected behavior, or reported issues."
---

# Issue Investigation and Fixing Rules

## 1. Understand the Issue

Before modifying code:

- Read the user's issue carefully.
- Identify the expected behavior.
- Identify the actual behavior.
- Determine the conditions under which the issue occurs.
- Check relevant source code, configuration, dependencies, and logs.
- Do not assume the root cause from the error message alone.

If the issue is ambiguous, inspect the code first and clearly state what is known and unknown.

---

## 2. Reproduce and Trace the Problem

Before fixing:

- Locate the entry point related to the issue.
- Trace the execution/data flow.
- Follow relevant function calls.
- Inspect state changes.
- Check error handling.
- Check asynchronous/threading behavior when relevant.
- Check lifecycle-related behavior when relevant.
- Check network/database interactions when relevant.

Prefer finding the root cause instead of applying a workaround.

---

## 3. Find the Root Cause

Determine:

- Why the current implementation produces the incorrect behavior.
- Which component is responsible.
- Whether the issue is caused by:
  - incorrect logic
  - incorrect state
  - lifecycle
  - race condition
  - null/invalid data
  - API behavior
  - database behavior
  - configuration
  - dependency/version
  - incorrect assumptions

Do not modify unrelated code.

Do not declare the issue fixed until the proposed change addresses the identified root cause.

---

## 4. Fix Strategy

When fixing the issue:

- Prefer the smallest correct change.
- Preserve existing architecture.
- Reuse existing utilities, repositories, services, and abstractions when appropriate.
- Do not introduce a new library unless necessary.
- Do not refactor unrelated code.
- Do not change public APIs unless required.
- Do not silently change existing behavior outside the scope of the issue.

If multiple solutions exist, prefer the solution that is:
1. Correct
2. Simple
3. Consistent with the existing architecture
4. Easy to maintain
5. Least likely to introduce regressions

---

## 5. Check for Side Effects

After implementing the fix, inspect:

- Callers of modified functions
- Consumers of modified data
- Related state
- Related API/database operations
- Error handling
- Edge cases
- Concurrent/asynchronous execution
- Lifecycle behavior
- Related features

Ask:

"Could this fix break another existing behavior?"

If yes, investigate and adjust the implementation.

---

## 6. Validation

After fixing:

- Build the affected module/project.
- Run relevant tests.
- Run lint/static analysis when available.
- Reproduce the original issue when possible.
- Verify the expected behavior.
- Check that unrelated functionality was not changed.

If the issue cannot be reproduced automatically, explain how the fix was validated.

Do not claim that an issue is completely fixed if it has not been verified.

---

## 7. Changes Summary

After completing the fix, report:

### Root Cause
Explain the actual cause in simple terms.

### Fix
Explain exactly what was changed.

### Files Changed
List the important modified files.

### Validation
List:
- Build result
- Tests
- Lint/static analysis
- Manual verification

### Remaining Risks
Mention anything that could not be verified or any remaining uncertainty.

---

## 8. Important Rules

- Never use `git reset --hard`.
- Never discard user changes.
- Never overwrite unrelated work.
- Never modify `.env` or secrets.
- Never hide errors just to make the application appear to work.
- Do not disable validation, tests, or error handling merely to make the issue disappear.
- Do not use temporary hacks unless explicitly requested.
- Do not modify unrelated code.
- Do not create a commit automatically unless explicitly requested.

---

## 9. If the User Says "Check Issue"

When the user asks to check an issue:

1. Investigate the issue.
2. Trace the relevant code.
3. Identify the likely root cause.
4. Explain the diagnosis.
5. Do not modify code yet unless the user explicitly asks to fix it.

---

## 10. If the User Says "Fix Issue"

When the user asks to fix an issue:

1. Investigate the issue.
2. Identify the root cause.
3. Modify the minimum necessary code.
4. Review the diff.
5. Build/test the affected functionality.
6. Verify the fix.
7. Report the result.

Do not stop after finding a suspicious line of code.
Trace enough of the execution flow to establish why it causes the issue.