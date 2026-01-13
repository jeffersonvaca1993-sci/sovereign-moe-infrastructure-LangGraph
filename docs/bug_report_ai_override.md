# Bug Report: AI Responds in Human Mode

**Severity**: High
**Status**: Open (To be fixed in next session)
**Date**: 2026-01-13

## Description
User reports that even when a conversation is set to "Human Mode" (Agent Manual), the AI ("JustiBot") continues to generate automatic responses.

## Expected Behavior
When `Conversation.status` is set to `pending_human`:
1.  The AI logic in `brain/src/main.py` (`process_conversation_batch`) should detect the status.
2.  It should print `🛑 Cable Broken` and **ABORT** execution.
3.  No message with `sender_type='agent'` should be generated automatically.

## Potential Causes
1.  **State Mismatch**: The Frontend might show "Human Mode", but the API call to update the database status (`/assign_mode` or similar) failed or wasn't sent.
2.  **Race Condition**: The user message arrives at Redis/Brain *before* the status update finishes committing to the DB.
3.  **Logic Bypass**: There might be a code path in `queue_worker` or `invoke_brain` that triggers a response before checking the DB status.

## Investigation Steps (Next Session)
1.  Verify the database value of `status` for the affected conversation using `dbgate` or `psql`.
2.  Check `Request Logs` to see if the `PATCH /conversations/{id}/status` (or `assign_mode`) was actually called.
3.  Review `brain/src/main.py`:
    *   Ensure `session.refresh(conversation)` is called if checking status effectively.
    *   Verify the check is done *inside* the transaction block where the message is processed.
