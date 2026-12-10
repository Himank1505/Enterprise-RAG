# Meridian Platform - Knowledge Base

Complete Q&A reference for the Meridian conversational automation platform.

Meridian is a fictional product. This corpus exists so the retrieval pipeline in this
repository can be run, evaluated, and tuned against a realistic document set without
depending on anyone's proprietary content. The structure — two heading levels, stable
question IDs — is what the indexer and tree walk expect; the subject matter is
interchangeable.

## General Overview

### GO-1: Tell me about Meridian

Meridian is a conversational automation platform for customer-facing operations. It
handles inbound and outbound conversations across voice and text, resolves routine
requests end to end, and hands off to a human agent with full context when a request
falls outside what it can complete on its own.

The platform is deployed primarily by organisations running high-volume support and
service operations, where a large share of contacts are repetitive status checks,
scheduling, and account changes. Meridian is designed to absorb that volume so human
agents spend their time on the exceptions.

A deployment consists of three parts: a conversation runtime that manages dialogue
state, a set of connectors into the systems of record where the real work happens, and
an authoring environment where operations teams define intents, flows, and guardrails.

### GO-2: What products make up the platform

Meridian is sold as one platform with four modules. Meridian Voice handles telephony
conversations, including barge-in, interruption recovery, and transfer. Meridian Chat
covers text channels — web widget, in-app messaging, and the major messaging networks.
Meridian Studio is the authoring and simulation environment. Meridian Insight is the
analytics layer over transcripts, containment, and task completion.

Voice and Chat share one dialogue runtime and one intent model, so a flow authored once
behaves consistently across channels. The channel-specific parts are narrow: prompt
phrasing, timeout handling, and how confirmations are presented.

### GO-3: What services do you offer alongside the product

Three engagement types. Guided implementation, where our team builds the first set of
flows with your operations staff and hands over authoring. Managed tuning, an ongoing
engagement where we review containment and accuracy weekly and adjust flows. And
advisory work, typically a short engagement to map which contact types are worth
automating before any build starts.

Most customers start with guided implementation for the first two or three use cases,
then move to self-service authoring once their team is comfortable in Studio.

### GO-4: Which use cases are you deployed for today

The most common are order and delivery status, appointment booking and rescheduling,
account balance and transaction queries, password and access resets, prescription
refills, and outbound payment reminders. These share a shape: the user wants a specific
fact or a small state change, the answer lives in a system of record, and the
conversation is short.

Deployments also cover triage, where Meridian collects structured details before routing
to the right human queue. Triage does not resolve the request but shortens handling time
because the agent starts with a complete picture.

### GO-5: What differentiates Meridian from alternatives

Three things customers cite. First, task completion rather than deflection: Meridian is
measured on requests resolved without human involvement, not on calls that failed to
reach an agent. Second, authoring that operations staff can actually use, so flow changes
do not queue behind an engineering backlog. Third, grounded answers — informational
responses are generated only from retrieved documents, and the platform returns a
fallback rather than composing an answer it cannot support.

### GO-6: What is the typical size of a deployment

The common range is 50,000 to 2 million conversations per month. Below roughly 20,000 the
authoring and tuning effort is hard to justify against the volume. There is no upper
limit in the architecture; the largest deployments run several million conversations a
month across multiple business units on shared infrastructure.

## Product & Capabilities

### PC-1: What channels does Meridian support

Inbound and outbound telephony over SIP, a web chat widget, in-app mobile messaging via
SDK, SMS, email, and the major messaging networks. Each channel is a transport in front
of the same dialogue runtime.

Channel capability is not uniform. Voice supports interruption and barge-in but cannot
present structured elements like carousels. Text channels support rich elements but have
no equivalent of a timeout, since the user may reply hours later. Flows declare which
channels they target, and Studio warns when a flow uses an element the target channel
cannot render.

### PC-2: Can Meridian handle outbound campaigns

Yes. Outbound campaigns are defined by a contact list, a flow, a calling window, and a
retry policy. Common uses are payment reminders, appointment confirmations, and renewal
notices.

Campaign pacing respects per-number retry limits and quiet hours by timezone, which are
configured per campaign and enforced by the runtime rather than left to the flow author.
Answering-machine detection routes to a separate branch so a voicemail receives a short
message instead of an interactive prompt.

### PC-3: Does the platform support multi-turn conversations with memory

Yes. The runtime maintains conversation state across turns: collected entities, the
current flow position, and a rolling history. A user can say "and what about the second
one" and the platform resolves the reference against what was discussed earlier.

State persists for the duration of a session and, for returning users on identified
channels, a configurable window afterwards — so a user who calls back within an hour is
not asked to repeat details already confirmed.

### PC-4: How does handoff to a human agent work

When a flow reaches an explicit escalation step, or confidence falls below the configured
threshold, or the user asks for a person, Meridian transfers to the appropriate queue.
The transfer carries a structured summary: the intent, entities collected, the actions
already taken, and the transcript.

On voice the transfer is a SIP refer with the summary attached as metadata, surfaced in
the agent desktop. On text channels the conversation moves into the existing agent
inbox with history intact. The platform does not drop a user into a queue with no
context; if the summary cannot be delivered, the transfer still completes and the
failure is logged.

### PC-5: Can it take actions in other systems or only answer questions

Both, and the distinction matters for how flows are built. Informational turns are
answered from retrieved documents. Transactional turns call a connector that performs a
real operation — rescheduling an appointment, issuing a refund, resetting a credential.

Transactional steps require explicit confirmation before executing and are idempotent
where the downstream system allows it, so a retry after a timeout does not produce a
duplicate. Actions that cannot be made idempotent are marked as such and the runtime
will not retry them automatically.

### PC-6: What languages are supported

Twenty-three languages in text and eleven in voice, the gap being where speech models of
acceptable quality are not available. Language is detected on the first substantive turn
and can be switched mid-conversation on user request.

Flow logic is language-independent; prompts and entity patterns are localised per
language. A flow authored in one language does not automatically work in another — the
prompts need translation and the entity patterns need review, since things like date
formats and address structure differ.

## Conversational AI & Voice

### CV-1: What speech recognition does the platform use

Meridian uses third-party streaming ASR, selected per language and deployment region
rather than standardised on one vendor. The runtime consumes a common streaming
interface, so the underlying engine can change without touching flow logic.

Recognition is biased per conversation state using the entities the current step expects.
A step collecting an account number weights numeric sequences; a step collecting a city
weights a place-name list. This contextual biasing is a large part of real-world accuracy
and is applied automatically from the flow definition.

### CV-2: How does the platform handle interruptions and barge-in

Barge-in is enabled by default on voice. The runtime monitors the inbound audio stream
while prompts play, and on detecting speech it stops playback and begins recognition.
Prompts can be marked non-interruptible where regulation requires a disclosure be heard
in full.

Distinguishing genuine interruption from background noise or a cough is the hard part.
The runtime uses an energy-plus-partial-transcript check: it stops the prompt on energy,
but if no plausible partial transcript materialises within a short window it resumes
rather than leaving the caller in silence.

### CV-3: What happens when the system does not understand the user

A graded recovery sequence. The first failure reprompts with a rephrasing of the
question. The second narrows the request, often offering explicit options instead of an
open question. The third escalates to a human.

The thresholds and the number of attempts are configurable per step, because tolerance
differs by context. Collecting a sixteen-digit card number warrants more retries than
confirming a yes or no, where repeated failure usually means something is wrong that
another reprompt will not fix.

### CV-4: Can the voice be customised

Yes. Deployments choose from the available neural voices per language, or supply a custom
voice built from recorded audio with the speaker's consent. Custom voice work is a
separate engagement because it requires a recording session and review.

Pronunciation of domain terms — product names, drug names, place names — is controlled
through a per-deployment lexicon. This matters more than voice selection in practice;
a natural-sounding voice that mispronounces your product name is worse than a plainer
one that gets it right.

### CV-5: How is latency managed on voice calls

Target end-to-end response latency is under 900 milliseconds from end of user speech to
start of platform audio. This is achieved by streaming throughout: partial transcripts
begin intent classification before the user finishes, retrieval runs against a warm
index, and synthesis streams its first audio chunk before the full response is generated.

Where a downstream connector is slow, the flow plays a short filler acknowledgement
rather than leaving dead air. Filler use is deliberately limited, since callers notice
when every turn is preceded by a stall phrase.

### CV-6: Does the platform detect caller sentiment or frustration

Yes, as a signal rather than a feature surfaced to the user. The runtime tracks
frustration indicators — repeated failures, raised voice energy, explicit complaint
language, requests for a person — and combines them into a score that can trigger
escalation before the configured retry limit is reached.

The score is also recorded against the conversation for analytics, which is how
operations teams find the flows that frustrate users most and fix them.

## AI & Technology

### AI-1: What is the overall architecture

Four layers. A channel layer terminating telephony and messaging transports. A dialogue
runtime holding conversation state and executing flows. A reasoning layer containing the
intent classifier, the retrieval pipeline, and the generation step. An integration layer
of connectors into systems of record.

The layers communicate over internal APIs and scale independently, which matters because
their load profiles differ: the channel layer scales with concurrent conversations, the
reasoning layer with turns per second.

### AI-2: Which parts of the stack are built in-house

The dialogue runtime, the flow execution engine, the authoring environment, the retrieval
pipeline, and the connector framework are built in-house. These encode the product's
behaviour and are where engineering effort concentrates.

Speech recognition, speech synthesis, and the base language models are third-party. These
are capital-intensive to build, improve rapidly outside our control, and are not where
the platform differentiates. The deliberate position is to own orchestration and treat
models as replaceable components.

### AI-3: How much of the system depends on third-party models

Every conversation touches at least one third-party model, so the dependency is real, but
it is contained by interface. ASR, TTS, and generation each sit behind an internal
interface with more than one implementation available, and the mapping from function to
provider is configuration.

What this buys is practical: when a provider degrades, raises prices, or deprecates a
model, the change is a configuration update and a round of regression testing rather than
a re-architecture. What it does not buy is independence — if every available provider for
a language degrades at once, quality in that language degrades.

### AI-4: Can we use our own models

Yes, for generation and for intent classification. A model is registered by pointing the
platform at an OpenAI-compatible endpoint and declaring its context window and supported
parameters. Self-hosted open-weight models are the common case, usually driven by a
requirement that no conversation content leave a particular network boundary.

The constraint is quality, not integration. A smaller self-hosted model will generally
underperform a current frontier model on the grounded-generation step, and that shows up
as more fallbacks. We recommend benchmarking against your own transcripts before
committing.

### AI-5: Can the platform run several models at once

Yes, and most deployments do. A single conversation commonly uses a small fast model for
intent classification and follow-up detection, a larger model for grounded answer
generation, and separate speech models. Routing is per step, declared in the flow.

Running several models concurrently is what makes the latency target reachable: the
cheap, fast decisions do not wait behind a large model, and the large model is invoked
only where its capability is needed.

### AI-6: How do you choose the right model for each step

Four factors, weighed in this order: whether the model can do the task at acceptable
quality on our evaluation set, latency at the required percentile, cost per thousand
turns at projected volume, and deployment constraints such as data residency.

The method is empirical. Each candidate runs against a held-out set of real transcripts
per language, scored on task completion and grounding faithfulness. Models are re-scored
quarterly and when a provider ships a significant revision, because the ranking changes
often enough that a one-time decision goes stale.

### AI-7: Do you use generative models, traditional machine learning, or both

Both, chosen by task. Generative models handle open-ended language work: understanding an
unconstrained utterance, rewriting a follow-up into a standalone question, composing a
grounded answer.

Traditional methods handle everything with a stable, well-defined output. Intent
classification on a fixed intent set, entity extraction for structured values, lexical
retrieval scoring, and sentiment indicators are classifiers, pattern matchers, and
ranking functions. They are faster, cheaper, and far easier to hold steady across
releases, which is why they are preferred wherever the task fits.

### AI-8: How do you prevent the system from inventing answers

Four mechanisms in sequence. Informational answers are generated only from retrieved
passages, and the generation prompt instructs the model to answer strictly from supplied
context. Retrieval confidence is checked before generation, and a weak match produces a
clarifying question rather than an answer. The generated answer is checked for support
against the retrieved passages, and an unsupported answer is replaced by a fallback.
Transactional steps never rely on generation at all — they read from the system of
record.

The honest framing is that this reduces unsupported answers substantially but does not
eliminate them. The residual rate is measured per deployment and reported, not claimed
to be zero.

### AI-9: How do you measure answer quality

Three measures. Task completion is the share of conversations where the user's request
was resolved without human involvement, determined from flow outcome and confirmed by
sampled review. Grounding faithfulness is the share of informational answers fully
supported by the retrieved passages, scored by human review on a sample and by an
automated judge on the full set. Retrieval hit rate is how often the correct document
reached the generation step at all.

Retrieval hit rate is tracked separately on purpose. When answer quality drops it is
usually retrieval that failed, not generation, and conflating the two sends tuning
effort to the wrong place.

### AI-10: How does retrieval work

A two-stage design. Lexical BM25 scoring runs first across the indexed corpus. When the
top score clears a confidence threshold, that result is used directly — this is the
common path and it is fast, with no model call involved.

When BM25 confidence is low, which generally means the user's wording does not overlap
the document's wording, the pipeline falls back to a hierarchical walk of the document
tree: a model selects the most relevant section, then the most relevant entry within
that section. This is slower but handles vocabulary mismatch, which is precisely where
lexical scoring fails.

### AI-11: Why use lexical retrieval rather than embeddings

Three reasons specific to this workload. The corpora are structured question-and-answer
documents where the user's phrasing often overlaps the stored question closely, which is
the case lexical scoring handles well. There is no embedding model to serve, no vector
store to operate, and no re-indexing pass when documents change. And the scores are
legible — when retrieval picks the wrong document, the term overlap explains why, which
makes the failure fixable.

The tradeoff is accepted rather than hidden: pure vocabulary mismatch is lexical
retrieval's weakness, and that is exactly what the hierarchical fallback exists to cover.

### AI-12: How are follow-up questions handled

Each turn is classified as a fresh question or a follow-up, by cheap heuristics first —
pronouns without antecedents, very short utterances, comparative phrasing — and a small
model where the heuristics are inconclusive.

A follow-up is rewritten into a standalone question using conversation history before it
reaches retrieval. "What about for enterprise" becomes "What is the pricing model for
enterprise". This matters because retrieval has no conversation memory: it scores the
query it is given, and an unresolved pronoun retrieves nothing useful.

### AI-13: What happens when a query is ambiguous

Rather than guessing, the platform asks. When retrieval returns several candidates with
similar scores, it presents them as options and waits. The user's reply is matched
against the pending options, and on a match the chosen document is used directly with no
further retrieval.

An unmatched reply is treated as a fresh query. This avoids the failure where a user
answers something adjacent to the question asked and gets trapped in a clarification
loop.

## Enterprise Integration

### EI-1: How does Meridian integrate with existing systems

Through connectors — declarative definitions of an external operation: endpoint,
authentication, request mapping, response mapping, timeout, and retry policy. Flows call
connectors by name and never contain transport detail.

Pre-built connectors cover the major CRM, ticketing, and contact-centre platforms.
Anything else is a custom connector against a REST or SOAP interface, which is
configuration rather than code in the common case.

### EI-2: Can it work with our telephony infrastructure

Yes, over SIP. Meridian registers as a SIP endpoint and receives calls routed from your
existing carrier or session border controller. No change of carrier is required and
existing numbers are retained.

The usual deployment pattern is partial routing: a subset of inbound traffic — one
number, or a percentage, or one IVR branch — is routed to Meridian while the rest
continues to the existing path. This allows comparison against the incumbent on live
traffic and a controlled ramp.

### EI-3: What CRM platforms are supported out of the box

Salesforce, Zendesk, and Microsoft Dynamics have maintained connectors covering contact
lookup, case creation and update, and activity logging. Zoho and Freshdesk have community
connectors maintained on a best-effort basis.

For anything else the custom connector path applies. In practice the work is less about
the CRM's API than about matching your data model — how a customer is identified, which
fields are authoritative, what a duplicate means in your system.

### EI-4: How is authentication to downstream systems handled

Credentials are stored in a secrets store, referenced by connectors by name, and never
written into flow definitions. Supported schemes are OAuth 2.0 client credentials and
authorization code, API keys, mutual TLS, and basic authentication over TLS.

Token acquisition and refresh are handled by the connector framework, which also handles
the case of a token expiring mid-conversation — the call is retried once with a fresh
token before the step is treated as failed.

### EI-5: Can Meridian be deployed in our own environment

Yes. Three models: multi-tenant cloud, single-tenant cloud in a dedicated account and
region, and self-hosted in your own Kubernetes cluster or VPC.

Self-hosted deployments still reach out for third-party model inference unless you supply
self-hosted models, which is the usual reason for choosing self-hosted in the first
place. A fully air-gapped deployment is possible with self-hosted ASR, TTS, and
generation, at a quality cost that should be measured before committing.

### EI-6: How do you handle systems that are slow or unavailable

Every connector declares a timeout and a failure branch, and the flow author must handle
the failure case — a flow with an unhandled connector failure will not pass validation.

At runtime, repeated failures to one connector trip a circuit breaker, so a degraded
downstream system does not hold conversations open until timeout. While the breaker is
open the flow takes its failure branch immediately, which usually means telling the user
the system is temporarily unavailable and offering a callback or a transfer.

### EI-7: Is there an API for building on top of the platform

Yes. A conversation API for starting and driving conversations programmatically, an
authoring API for managing flows and documents as code, and a webhook system emitting
conversation lifecycle events.

The authoring API is what teams use to keep flow definitions in version control and
promote them through environments, rather than editing directly in production. This is
the recommended pattern for any deployment past the initial pilot.

## Customization & Extensibility

### CE-1: Who can build and change conversation flows

Studio is built for operations staff rather than engineers. Flows are composed from steps
— ask, confirm, call a connector, retrieve and answer, branch, escalate — in a visual
editor with a simulator for testing against sample inputs.

Engineering involvement is needed for new custom connectors and for custom code steps.
Everything else, including prompt wording, thresholds, branching, and escalation rules,
is intended to be changed by the team that owns the operation.

### CE-2: Can we add custom logic that the standard steps do not cover

Yes, through code steps: sandboxed functions in Python or JavaScript, receiving
conversation state and returning values back into it. They are subject to a CPU and
wall-clock budget and cannot open arbitrary network connections — outbound calls go
through connectors so they are observable and governed.

Code steps are a deliberate escape hatch rather than the primary authoring surface. A
deployment where most logic lives in code steps has usually outgrown what the flow model
expresses well, and that is worth a design conversation.

### CE-3: How do we manage different environments

Deployments get separate development, staging, and production environments with
independent configuration, credentials, and document corpora. Flows are promoted between
them as versioned artefacts.

Promotion is explicit and auditable: who promoted what, when, and a diff against the
previous version. Rollback restores the previous version of a flow without affecting
conversations already in progress, which continue on the version they started on.

### CE-4: Can the platform be white-labelled

Yes, for customer-facing surfaces: the chat widget, email templates, and voice persona
are brandable, and the widget can be served from your own domain. The authoring
environment is not white-labelled.

### CE-5: How are the knowledge documents managed

Documents are structured Markdown with two heading levels: a section heading and an entry
heading carrying a stable identifier. The identifier is what analytics and evaluation
reference, so it must not change when text is edited.

Documents are uploaded through Studio or the authoring API, indexed on write, and
versioned. The stable identifiers are what make per-document retrieval metrics possible —
without them you can see that retrieval is failing but not on what.

### CE-6: Can different business units have separate configurations

Yes. A deployment can contain multiple workspaces, each with its own flows, documents,
connectors, and users, sharing the underlying infrastructure and contract. Analytics roll
up across workspaces or report per workspace.

This is the normal arrangement for large organisations where, say, retail banking and
card services run separate operations with different systems of record but want one
platform contract and one view of performance.

## Data, Security & Privacy

### DS-1: Where is conversation data stored

In the region selected at deployment. Available regions are the European Union
(Frankfurt), the United States (Virginia and Oregon), the United Kingdom (London), India
(Mumbai), and Australia (Sydney). Conversation content, transcripts, and derived
analytics stay within the selected region.

Regional selection covers data at rest and primary processing. Where a third-party model
provider has no presence in the selected region, that step either routes to the nearest
compliant region or is disabled, depending on the deployment's residency requirement.
Which of the two applies is a configuration decision made explicitly, not a default.

### DS-2: Is conversation data used to train models

No. Conversation content is not used to train or fine-tune any model, ours or a
provider's. Agreements with model providers include zero-retention terms where the
provider offers them, and providers that do not offer zero retention are not used for
conversation content.

Aggregate operational metrics — latency, containment rate, error counts — are used to
improve the platform. These contain no conversation content.

### DS-3: How long is data retained

Transcripts default to 90 days, audio recordings to 30 days, and derived analytics to 25
months. Each is configurable, including down to not retaining audio at all.

Retention is enforced by a deletion process that covers backups, so a deleted transcript
does not persist in a snapshot beyond the backup retention window, which is 35 days.
Deletion requests issued before that window elapses are satisfied when the affected
backup expires, and this is stated plainly rather than described as immediate.

### DS-4: Can we request deletion of our data

Yes, three ways: per conversation through the API, per end user as a subject deletion
request covering all conversations linked to an identifier, and the full deployment on
contract termination.

Deployment-wide deletion completes within 30 days of request, with the backup caveat
above, and a certificate of deletion is issued on completion.

### DS-5: How is sensitive information handled in transcripts

Detected sensitive values — card numbers, national identifiers, bank accounts — are
redacted before the transcript is written. Redaction happens in the pipeline, so the
unredacted value is never persisted.

On voice, audio containing a spoken card number is suppressed for the duration of
collection where the flow marks a step as sensitive. The pattern set is configurable
because what counts as sensitive varies by jurisdiction and sector.

### DS-6: What certifications do you hold

SOC 2 Type II, audited annually, with the report available under NDA. ISO 27001
certification for the information security management system. HIPAA compliance with a
BAA available for healthcare deployments. GDPR and the Indian DPDP Act are supported
through data processing agreements, regional residency, and the subject rights workflows
above.

PCI DSS is not held. Deployments handling card data use the sensitive-step suppression
above so card numbers are captured by a compliant downstream processor rather than
entering the platform.

### DS-7: How is access to our deployment controlled

Single sign-on over SAML 2.0 or OIDC, with role-based access control. Roles separate flow
authoring, document management, analytics access, and administration, and transcript
access is a distinct permission because transcripts contain customer data that most
authors do not need.

All administrative actions and all transcript access are logged to an audit trail
exportable to your SIEM.

### DS-8: Is data encrypted

In transit, TLS 1.2 or higher on all external connections, and mutual TLS between
internal services. At rest, AES-256 with keys managed in the cloud provider's key
management service. Customer-managed keys are available on single-tenant and self-hosted
deployments.

## Performance & Reliability

### PR-1: What uptime do you commit to

99.9% monthly for the standard tier and 99.95% for the enterprise tier, measured on
conversation acceptance — the platform's ability to accept and run a conversation.
Service credits apply against the monthly fee when the commitment is missed.

Degradation of a third-party model provider is covered by the commitment, because
provider failover is our responsibility. Failure of your own downstream systems is not,
since the platform cannot complete a transaction against a system that is down.

### PR-2: What response latency should we expect

On voice, under 900 milliseconds at the median and under 1.4 seconds at the 95th
percentile, from end of user speech to start of platform audio. On text, under 1.2
seconds at the median.

These figures exclude time spent in your downstream systems. A connector call to a
mainframe that takes four seconds puts the turn at over four seconds regardless of
platform performance, which is why connector latency is reported separately in analytics.

### PR-3: How many concurrent conversations can the platform handle

The architecture has no fixed ceiling; capacity is provisioned per deployment. Production
deployments run from a few hundred to several thousand concurrent voice conversations.
Text concurrency is higher for the same infrastructure because text conversations are
mostly idle.

Capacity is agreed as a committed concurrency level with headroom above it. Exceeding
committed concurrency queues new conversations rather than degrading those in progress,
which is the deliberate choice — a caller waiting briefly is better than every active
caller experiencing dead air.

### PR-4: What happens during a platform failure

Conversations in progress on a failed node are lost; voice calls are released and the
caller hears a carrier failure. There is no live migration of in-flight conversation
state between nodes.

New conversations route to healthy nodes within seconds. For voice, deployments are
configured with a failover destination at the SIP level — usually the existing IVR or an
agent queue — so a total platform outage routes callers to the previous path rather than
failing the call.

### PR-5: How do you handle traffic spikes

Autoscaling on conversation acceptance rate, with a warm pool sized to the committed
concurrency so a spike does not wait for cold starts. Scaling the reasoning layer is
faster than scaling the channel layer, since the channel layer holds long-lived
connections.

Known spikes — a campaign launch, a billing cycle, a product recall — should be
communicated in advance so the warm pool is raised beforehand. Unannounced spikes are
handled, but the first minute may queue.

### PR-6: Do you have disaster recovery

Yes. Within a region, data is replicated across availability zones synchronously, and the
platform survives the loss of one zone without data loss. Cross-region recovery is
asynchronous with an RPO of 15 minutes and an RTO of four hours, and requires explicit
failover because cross-region failover may conflict with a residency requirement.

Recovery procedures are tested twice yearly and the test results are available to
customers on request.

## Accuracy & Operations

### AO-1: What accuracy should we expect

Intent classification lands at 92% to 97% on a tuned deployment, varying with how
distinct the intent set is. Entity extraction for structured values exceeds 98%. Grounding
faithfulness on informational answers runs at 95% or better.

Task completion, the measure that actually matters commercially, is 55% to 80% of
addressed contacts. The range is wide because it depends far more on how much of your
contact volume is genuinely automatable, and on whether your systems of record expose the
operations needed, than on model quality.

### AO-2: How long does it take to reach target accuracy

A new use case typically reaches acceptable accuracy within two to four weeks of live
traffic. The first week usually sits well below target: real users phrase things in ways
the design did not anticipate, and the first round of tuning is mostly adding those
phrasings.

Accuracy continues improving for roughly three months before plateauing. Deployments that
stop tuning after go-live see accuracy drift downward as product, policy, and customer
language change.

### AO-3: How do we monitor performance

Insight reports containment, task completion, escalation reasons, retrieval hit rate,
latency percentiles, and per-connector error rates. Reports are available per flow, per
intent, and per document.

The per-document retrieval view is the most used in practice: it shows which documents
are retrieved when they should not be, and which are never retrieved at all. Both are
usually fixable by editing the document rather than by changing anything in the model
configuration.

### AO-4: How do we test changes before they go live

Studio's simulator runs a flow against individual sample inputs or a saved regression
set. A regression set is a collection of utterances with expected outcomes, built up from
real transcripts.

Changes can also be released to a percentage of live traffic with the previous version
serving the remainder, and Insight reports both arms side by side. This is the
recommended approach for any change to retrieval thresholds, where the effect on
behaviour is hard to predict from the simulator alone.

### AO-5: What happens when the knowledge base is wrong or out of date

The platform answers from what it was given, so a stale document produces a confidently
wrong answer. This is the most common cause of quality complaints in mature deployments
and it is a content problem rather than a model problem.

Two mitigations. Documents carry a review date and Insight flags frequently retrieved
documents past it. And escalation reasons are categorised, so answers users rejected
point to the specific documents that need attention.

### AO-6: Who is responsible for ongoing tuning

Under self-service authoring, your operations team, with our support through the standard
support channel. Under a managed tuning engagement, our team performs weekly review and
adjustment with your sign-off on changes.

Most deployments start managed and move to self-service within two to three quarters.
The transition is the point of the guided implementation model — handing over capability
rather than retaining it.

## Implementation & Support

### IS-1: How long does implementation take

A first use case reaches production in six to ten weeks. Roughly: two weeks of discovery
and design, three to four weeks of build and integration, two weeks of internal testing,
and one to two weeks of staged live ramp.

Integration work drives the schedule more than anything else. A deployment against modern
REST APIs completes near the bottom of that range; one requiring new interfaces onto a
mainframe or a middleware layer runs past the top of it.

### IS-2: What do you need from us

A named operations owner who knows the contact types being automated, technical contacts
for each system to be integrated, access to a non-production instance of those systems,
a sample of real transcripts or call recordings, and the current policy documents
governing what agents are permitted to tell customers.

The transcript sample matters most and is most often underestimated. Flows designed from
how an organisation believes customers phrase requests consistently miss how they
actually do.

### IS-3: What training is provided

Studio authoring training for the operations team, two half-day sessions plus exercises.
An administration session covering access control, environments, and promotion. And a
supervisor session on Insight and on interpreting escalation data.

Training is scheduled during the build phase rather than after go-live, so your team
participates in building the first flows rather than inheriting them.

### IS-4: What support is included

Standard support covers business hours in your region with a four-hour response target
for high-severity issues and next-business-day for everything else, through a ticketing
portal and email.

Enterprise support adds 24×7 coverage for high-severity issues with a one-hour response
target, a named technical account manager, and a quarterly review. Severity definitions
are contractual: high severity means conversations are failing, not that a report looks
wrong.

### IS-5: Is there a trial or proof of concept

Yes. A four-week proof of concept covering one use case against a non-production copy of
your systems, with a fixed fee credited against the first year's licence if the
deployment proceeds.

The proof of concept deliberately uses real transcripts and real system integration
rather than a demo environment, because a scripted demonstration answers a question
nobody has. What is being tested is whether your contact volume is automatable and
whether your systems expose what the flows need.

### IS-6: What happens at the end of the contract

Conversation data and analytics are exported in a documented format. Flow definitions
export as JSON artefacts, and knowledge documents export as the Markdown they were
authored in. Platform data is deleted within 30 days of termination with a certificate
issued.

Flow definitions are portable as data but not directly runnable elsewhere, since they
reference the platform's step model. The knowledge documents are plain Markdown and carry
no lock-in.

## Cost & Commercial

### CC-1: How is the platform priced

Two components. A platform fee covering the deployment, environments, authoring, and
support, billed annually by tier. And usage, billed per conversation, with voice and text
priced separately because voice carries speech processing cost that text does not.

A conversation is a complete session regardless of turn count, which is deliberate: per-turn
pricing penalises the clarification and confirmation steps that make conversations work
properly, and we would rather not price against our own quality guidance.

### CC-2: What drives the usage cost

Channel first — voice costs several times text for the same conversation, because ASR and
TTS are the dominant per-conversation cost. Then conversation length, which affects model
cost. Then which models the deployment uses, since a frontier generation model on every
turn costs materially more than a small model with a frontier fallback.

Retrieval contributes little, because the lexical path involves no model call at all.
Deployments where the tree-walk fallback fires on most queries see a noticeable
difference, which is a reason to tune the confidence threshold rather than leave it at
the default.

### CC-3: Is there a minimum commitment

Annual contracts with a committed usage volume, which sets the unit rate. Monthly
contracts are available at a 25% premium on the platform fee and the list usage rate,
intended for proof-of-concept extension rather than steady state.

Committed volume is drawn down monthly; unused commitment does not carry past the
contract year. Overage above commitment bills at the committed unit rate, not a penalty
rate.

### CC-4: Are there volume discounts

Yes, banded on committed annual conversation volume. The bands are at 500,000, 2 million,
and 10 million conversations annually, with the unit rate falling at each. Multi-year
commitments attract a further discount in exchange for rate certainty.

### CC-5: What costs are not in the platform and usage fees

Telephony carriage, which stays with your carrier. Custom connector development beyond
what is in the implementation statement of work. Custom voice development. Professional
services past the agreed implementation scope. And, for self-hosted deployments, your own
infrastructure and any self-hosted model serving.

There is no separate charge for environments, seats, API calls, or stored documents. Those
are in the platform fee, and seat-based charging in particular works against the goal of
getting the operations team into the authoring environment.

### CC-6: How does this compare to building in-house

An in-house build reaching comparable capability is generally a team of six to ten
engineers over twelve to eighteen months, plus ongoing operation. The orchestration layer
is the expensive part, not the model integration — dialogue state, barge-in recovery,
connector reliability, and the authoring environment are where the time goes.

Building in-house is the right answer where conversational automation is itself the
product, or where the volume is large enough that per-conversation economics dominate
platform cost. It is usually the wrong answer where it is a supporting capability for an
operation whose actual business is something else.

### CC-7: Are there discounts for non-profit or educational use

Yes. Registered non-profits and accredited educational institutions receive a reduced
platform fee and a reduced usage rate, applied on verification of status.

## Roadmap & Strategy

### RS-1: What is on the roadmap for the next year

Four themes. Broader voice language coverage, targeting eleven languages to eighteen as
speech model quality permits. A regression and evaluation suite in Studio, so held-out
transcript sets are first-class rather than maintained outside the platform. Finer-grained
model routing, allowing per-step model selection to be driven by runtime signals rather
than static flow configuration. And expanded native connectors, prioritised by what
customers currently build custom.

Specific dates are shared under NDA during a commercial conversation, because committing
publicly to dates for work that depends on third-party model availability has not served
customers well.

### RS-2: How often do you release

The platform releases fortnightly, with changes deployed behind flags and enabled per
deployment. Anything affecting conversation behaviour — retrieval thresholds, model
defaults, prompt templates — is opt-in per deployment rather than applied automatically,
because a silent change to retrieval behaviour on a tuned production deployment is a
quality incident.

Security patches deploy outside the fortnightly cycle as needed.

### RS-3: How do customers influence the roadmap

Enterprise customers have a quarterly review where requests are logged against the
roadmap. Requests appearing across several customers are prioritised over single-customer
requests, and single-customer work is available as funded development with the resulting
capability becoming part of the platform.

### RS-4: What is your position on model providers changing

Models are treated as replaceable components behind internal interfaces, which is the
direct consequence of expecting the provider landscape to keep moving. Provider changes
are a configuration and regression-testing exercise.

The strategic position is that the orchestration layer — dialogue management, grounding,
connector reliability, authoring — is the durable asset, and that betting the product on
any single model provider's roadmap is a risk not worth taking. This is also why the
platform supports customer-supplied models rather than treating that as an edge case.

### RS-5: What happens if the company is acquired or ceases operation

Contracts include a source code escrow arrangement available to enterprise customers,
releasing on defined trigger events including cessation of operation. Knowledge documents
are plain Markdown and flow definitions export as documented JSON, so the content and
configuration are portable regardless.

This does not make the platform self-hostable overnight by a customer team, and it would
be misleading to imply otherwise. It protects against total loss of access, not against
the cost of migration.
