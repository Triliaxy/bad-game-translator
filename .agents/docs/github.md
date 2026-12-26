# GitHub

These rules cover issues, pull requests, reviews and comments. The user must have asked for the message to be posted. If they only asked for a draft, show it without posting.

## Every message

1. Start with the disclosure line from [AGENTS.md](../../AGENTS.md#disclose-agent-written-messages).
2. Write the user's name without `@`, so that GitHub does not notify them.
3. State only what you checked. Say which tests you ran and what you did not test, such as another graphics card.
4. Remove private content: game text, file names from a game, personal paths, job reports from `local/`, credentials and email addresses. Replace examples with invented text.

Do not present a guess as the user's opinion, and do not agree to licensing, legal or release decisions for them. Ask the user first.

## Issues

Look for an existing issue first. Use the form that fits: [bug report](../../.github/ISSUE_TEMPLATE/bug_report.yml) or [feature request](../../.github/ISSUE_TEMPLATE/feature_request.yml). `gh issue create --body` bypasses these forms, so read the file, use each field's label as a `###` heading and answer every required field. In the author field, choose the AI agent option and keep the disclosure line at the top. A settings code such as `BGT1-fr-fr-5-chaos-8-104729` is safe to share, as it contains no text or paths.

## Pull requests

Fill in the [pull request template](../../.github/PULL_REQUEST_TEMPLATE.md), including when you use `gh pr create --body`, and follow the [checklist](../../CONTRIBUTING.md#pull-request-checklist). Tick only what has actually been done. Leave the first box for the user to confirm: it covers their review and their right to submit the change.

The user remains responsible for the contribution and must have reviewed it before submission. See [AI-assisted contributions](../../CONTRIBUTING.md#ai-assisted-contributions).

## Reviews and replies

Reply only when you have something to add: a fix with its commit, a question or a reason for not making a change. Do not mark a discussion as resolved if the reviewer still has to confirm it.
