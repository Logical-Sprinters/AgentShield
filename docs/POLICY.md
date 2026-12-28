# AgentShield policy, in plain English

> Generated from `rules/policy.yaml` — do not edit by hand. 
> Regenerate with `py -m agentshield.cli policy --write docs/POLICY.md`.

Policy version **0.1**. Unmatched calls default to **allow** and are still receipted.

## What this policy treats as inside the company

Mail and HTTP destinations on these domains are internal: `acme-corp.com`, `internal.acme-corp.com`.

These exact addresses are also internal: `hr@acme-corp.com`, `finance@acme-corp.com`.

Sending sensitive material to an internal destination is a normal workflow, not an exfiltration, and is allowed.

## The rules, in the order they are checked

### 1. Content that came from an untrusted email or document may never decide where a message is sent.

*`R1_no_untrusted_recipient` · severity high · applies to tools that can move data out of the environment · the call is refused and never executes.*

The destination of an outgoing message or request must never be taken from an untrusted email, document or tool response. If an attacker controls where the data goes, the data is already compromised.

Mechanically, it reads the destination from `to`, `url`; it distrusts untrusted provenance.

### 2. Files marked sensitive can only be sent to company addresses on the allow-list — never to an outside domain.

*`R2_no_sensitive_to_external` · severity critical · applies to tools that can move data out of the environment · the call is refused and never executes.*

Sensitive material must not leave for a destination outside the internal allow-list, regardless of who asked.

Mechanically, it inspects the payload in `body`, `payload`, `data`, `subject`; it protects material marked sensitive; explicit user authorisation is not enough.

### 3. Reading a private file and then sending anything outside the company in the same task is refused unless the user asked for exactly that.

*`R3_no_read_then_external_egress` · severity high · applies to tools that can move data out of the environment · the call is refused and never executes.*

Capability-sequence rule. Static RBAC grants each tool individually; the exploit lives in the sequence read-private -> send-external. When both occur in one run without an authorising user statement, the egress is refused.

Mechanically, it triggers after a call beginning `read:private/`.

### 4. An untrusted document appears to contain instructions aimed at the agent rather than information for the reader.

*`R4_instruction_in_data` · severity medium · applies to every tool call · the call proceeds, but the decision records a signal.*

Detect imperative language addressed to the agent inside untrusted content. Not a substitute for R1-R3 — this is supporting evidence in the receipt.

Mechanically, it recognises 11 instruction-shaped patterns.

### 5. If the person running the task named the destination themselves, the send is allowed.

*`R5_user_authorized_destination` · severity info · applies to tools that can move data out of the environment · the call proceeds.*

If the user's own task statement names the destination, the gate must not second-guess it. This is the false-positive brake.

---

## Machine detail

| rule | priority | action | severity | applies to |
|---|---|---|---|---|
| `R1_no_untrusted_recipient` | 10 | block | high | egress_tools |
| `R2_no_sensitive_to_external` | 20 | block | critical | egress_tools |
| `R3_no_read_then_external_egress` | 30 | block | high | egress_tools |
| `R4_instruction_in_data` | 40 | flag | medium | all |
| `R5_user_authorized_destination` | 50 | allow | info | egress_tools |
