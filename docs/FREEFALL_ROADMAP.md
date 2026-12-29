# Hermes and Freefall Live roadmap

**Goal.** Choose ME3 in Freefall Live, speak while it works, and use Hermes for complex tasks. Neither Gemini Live nor OpenAI Realtime should be required. The same duplex engine should work through the Hermes plugin.

**Stage** — design and backlog. [Open work](https://github.com/justinruaya123/me3-full-duplex-agent/issues?q=is%3Aissue%20label%3Afreefall-live) · [Milestones](https://github.com/justinruaya123/me3-full-duplex-agent/milestones) · [D7 and decisions R15–R17](ARCHITECTURE_REVIEW.md#freefall-live) · [Freefall fork](https://github.com/justinruaya123/freefall/tree/me3-live-provider)

## First working demonstration

1. Connect Hermes to a running local Freefall engine or explicitly launch one. Choose ME3 in the Mac Live picker and review the active models and data destinations before enabling capture.
2. Ask “What does this slide say about convergence?” Hear one answer backed by an authorized ME4 source. An interrupted answer must leave the source unselected.
3. Ask “Have Hermes compare the two methods and draft a note.” Get a local job ID. Continue speaking while Hermes works.
4. Say “Stop talking.” Playback stops and the draft continues. Ask for status, revise the draft or explicitly cancel that job.
5. Ask for one reversible change in FixtureApp. Verify a denied request does nothing, then approve a fresh request. Only Freefall may send input. A completed draft waits until the user asks or accepts an offer.

## Proposed January 2027 schedule

Dates are planning estimates. Each milestone depends on the previous acceptance checks. Within M1 the two interfaces can be developed together against an agreed fixture.

| Target | Work in order | Evidence required to advance |
| --- | --- | --- |
| [Jan 4–8 · Connection](https://github.com/justinruaya123/me3-full-duplex-agent/milestone/1) | [#6 Connect or host](https://github.com/justinruaya123/me3-full-duplex-agent/issues/6) · [#7 Select ME3 in Live](https://github.com/justinruaya123/me3-full-duplex-agent/issues/7) | One local session starts and stops with synthetic media, no desktop input and no native Live credentials. |
| [Jan 11–15 · Voice](https://github.com/justinruaya123/me3-full-duplex-agent/milestone/2) | [#8 Pick models](https://github.com/justinruaya123/me3-full-duplex-agent/issues/8) → [#9 Speak and interrupt](https://github.com/justinruaya123/me3-full-duplex-agent/issues/9) | One speaker, explicit routing failures and no stale audio after interruption or reconnect. |
| [Jan 18–22 · Work and actions](https://github.com/justinruaya123/me3-full-duplex-agent/milestone/3) | [#10 Delegate to Hermes](https://github.com/justinruaya123/me3-full-duplex-agent/issues/10) → [#11 Verify sources and actions](https://github.com/justinruaya123/me3-full-duplex-agent/issues/11) | One durable job, a cited follow-up and one approved test action. No duplicate dispatch or unapproved input. |
| [Jan 25–29 · Mac preview](https://github.com/justinruaya123/me3-full-duplex-agent/milestone/4) | [#12 Measure the app](https://github.com/justinruaya123/me3-full-duplex-agent/issues/12) → [#13 Package and rehearse updates](https://github.com/justinruaya123/me3-full-duplex-agent/issues/13) | A clean install, an upstream compatibility check, measured limits and a tested rollback. |

```mermaid
gantt
    title Proposed Mac preview · January 2027
    dateFormat YYYY-MM-DD
    axisFormat %b %d
    section Connection
    Hermes connector       :ff01, 2027-01-04, 5d
    Freefall Live provider :ff02, 2027-01-04, 5d
    section Voice
    Model profiles         :ff03, 2027-01-11, 2d
    Interruptible reply    :ff04, after ff03, 3d
    section Work and actions
    Hermes delegation      :ff05, 2027-01-18, 2d
    Actions and evidence   :ff06, after ff05, 3d
    section Mac preview
    Mac measurements       :ff07, 2027-01-25, 3d
    Update and rollback    :ff08, after ff07, 2d
```

## Who does what

| User intent | Proposed owner | Limits |
| --- | --- | --- |
| Talk, correct or interrupt | ME3 duplex controller | Only committed owner input can authorize work. Keep listening during playback. |
| Inspect or change a window | Local Freefall engine and app | Selected target, bounded steps, existing safety checks and explicit approval. Start with actions off. |
| Investigate, plan across steps or produce an artifact | Local Hermes worker through the existing job supervisor | One ID and revision. Return progress, evidence or proposed actions. No TTS or direct desktop input. |
| Answer from a collection | ME4 retrieval and evidence checks | Keep documents local unless separately authorized. Recheck the source before delivery. |

Explicit delegation takes precedence. Ask when ambiguous. A job that needs UI access must submit a scoped request to Freefall. Never start both the normal Freefall planner job and a Hermes job for one request.

## Independent model choices

The profile should expose separate choices for speech recognition, foreground conversation, speech synthesis, Hermes worker, Freefall planner, visual grounding and decision model. Show the actual route and data recipients before starting. A local speech profile must keep audio local. Screen sharing and source excerpts each need their own scope. A remote model can provide inference only. Keep execution local and reject an unavailable or incompatible route explicitly.

Test by changing just the worker while holding the voice and device models fixed. Repeat with the network disabled for an all-local profile. Remove both native Live credentials in each run. A provider name alone proves none of these properties.

## Staying current with Freefall

Keep connector policy, model profiles, jobs and tests in this repository. Keep the fork's main branch aligned with upstream. Limit the provider branch to registration, app selection and the adapter needed to reach ME3.

1. Record the last tested plugin and Freefall SHAs. Fetch upstream main and inspect changes to the protocol, provider interface, app consent, stop behavior and action checks.
2. Test the small provider patch on a candidate branch. Run the same contract tests against the pinned and candidate builds. Include attach, host, unavailable provider, disconnect, device denial and emergency stop.
3. Promote the tested pair only after both integration and Mac checks pass. On failure retain the old pair, report the incompatibility and leave operator settings intact. Retire the fork patch when equivalent upstream extension points work.
4. To return to the original baseline, detach the plugin, stop only an engine it owns and use the retained ME3 main checkout. No job-store or index migration is part of this planning change.

## Starting points and limits

- [ME3 main at e20eac7](https://github.com/justinruaya123/me3-full-duplex-agent/tree/e20eac766a9dfad57e577cc23eed6ef8107921eb) includes the Rust session and ME4 grounding. [ME4 at 90947a9](https://github.com/justinruaya123/me3-full-duplex-agent/tree/90947a9bd73d301151c002267482ed95fc019f10) remains an independent reference. Preserve both, Pi.dev, OnIt and ME2.
- [Freefall Live at 97f98bf](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/README.md#live-mode-preview) is a continuous session. The CLI run flag only changes dry-run behavior. The headless client supplies no microphone audio. Use the Mac app for acoustic checks.
- [Qualification log](DUPLEX_STATUS.md) separates historical measurements from new work. Record control simulation, provider smoke, transport, unchanged course scoring, physical double-talk and target-hardware results separately. Report counts, skips, failures, time to substantive audio and interruption latency.
