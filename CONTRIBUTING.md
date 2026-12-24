# Contributing to Rowpadi

Thanks for helping build a naira-first wallet that keeps everyday people's money private — honestly.

## Good first contributions
- Quickstart/architecture clarity: could a new developer run the tests and explain shield → confidential balance → unshield in one minute?
- Plain-language privacy wording: "balance confidential, legs public" in words a first-time user understands in seconds.
- Demo feedback: finding Payment links / Private Link, Safety PIN sense, low-end Android and low-data performance.

Check open issues labelled `help wanted` and `good first issue` first.

## Ground rules
- **Never commit secrets.** No API keys, seed phrases, private keys, passwords or real PINs — in code, issues, screenshots or logs. `.env.example` placeholders only.
- **Honest claims only.** No "anonymous", "untraceable", "instant payout", "best rate" or yield/interest language for Saving. Preview stays labelled preview; Phase 2 stays Phase 2.
- **Tests first.** Run `python3 -m unittest discover -s tests` before and after your change (29 mocked tests, no network, no funds). Add a test for behaviour you change.
- **Real funds guard stays.** Nothing may bypass `ROWPADI_ALLOW_REAL_FUNDS` + `confirm_real_funds=True`.
- Small, focused pull requests with a clear description beat big rewrites.

## Reporting bugs
Open an issue with: what you did, what you expected, what happened, device/browser if it is the demo, and screenshots with sensitive details blurred. Security problems go to partners@rowpadi.com instead — see SECURITY.md.
