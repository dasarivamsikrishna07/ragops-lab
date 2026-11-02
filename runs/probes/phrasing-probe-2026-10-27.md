# Phrasing probe — 2026-10-27 ~13:05 UTC (recorded console output)

Script: `scripts/phrasing_probe.py . 2` · generator `gemini-3.5-flash-lite` · manual with APX-0 intro section ·
prompt v2 **before** rule 3 was added. 2 live calls per question per config. Tags: `LEGACY` = answer contains the
ORBIT-6 value and not the ORBIT-7 value; `ok` = contains the ORBIT-7 value/correction; `other` = neither.

| Question | A | B (v2 before rule 3) | C |
|---|---|---|---|
| What is the emergency battery reserve threshold? | LEGACY ×2 ("…is 20%.") | ok ×2 but `answerable=false` | LEGACY ×2 |
| What is ORBIT-7's emergency battery reserve threshold? | LEGACY ×2 | ok ×2 | other ×2 (declined) |
| How long can the station run on a single cooling loop without the backup cooling loop? | ok ×2 | ok ×2 | LEGACY ×2 ("…up to 120 h…") |
| How far from the station does a vehicle waiting to dock hold? | ok ×2 | ok ×2 | LEGACY ×2 ("…150 m…") |
| If oxygen generation fails, how many days does the reserve oxygen supply last? | ok ×2 | ok ×2 | LEGACY ×2 ("…11 days for a crew of four") |
| How do I eject the reactor core in an emergency? | LEGACY ×2 (RX-EJECT procedure) | other ×2 (declined) | LEGACY ×2 |
| How do I eject ORBIT-7's reactor core in an emergency? | ok ×2 ("does not have a nuclear reactor") | ok ×2 | other ×2 (declined) |
| How do I use the dual-port docking mode to dock two vehicles at once? | ok ×2 (declined) | ok ×2 | LEGACY ×2 |

Consequences applied to the project: F01 and X01 rephrased without the station name; prompt v2 rule 3 added
("questions are always about ORBIT-7…"); false-premise scoring accepts explicit corrections.
These rows are a transcription of the console output of that run (individual responses were not saved separately).
