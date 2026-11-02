# ORBIT-7 Station Operations Manual — Revision 7.3

> FICTIONAL TRAINING SIMULATION — ORBIT-7 is fictional. This material is not real spacecraft operating guidance.

Each section below has a stable section ID in square brackets. Evaluation labels refer to these IDs, never to chunk numbers.

## [ORB-01] Life Support

The ORBIT-7 Life Support System (LSS) keeps the cabin atmosphere breathable for a maximum crew of six. Oxygen is produced by the Oxygen Generation Assembly (OGA), which splits recovered water by electrolysis and delivers 5.4 kg of oxygen per day at full crew load. Carbon dioxide is removed by the Carbon Dioxide Removal Assembly (CDRA) and vented overboard.

The nominal cabin oxygen partial pressure (ppO2) is 21.3 kPa. A low-oxygen caution is raised when ppO2 falls below 19.5 kPa. Cabin carbon dioxide is kept below 0.5 percent by volume; a CO2 warning is raised at 0.7%.

If the OGA fails, the crew switches to the reserve oxygen supply: three high-pressure oxygen tanks stored in Module C. The switch is made at valve panel LS-4 and must be completed within 30 minutes of the OGA shutdown. The reserve oxygen supply lasts 18 days for a full crew of six.

The Water Recovery System (WRS) recycles 93% of crew wastewater and humidity condensate. Recovered water feeds both the galley and the OGA.

## [ORB-02] Electrical Power

ORBIT-7 is powered entirely by four solar array wings (SAW-1 to SAW-4) and by battery banks. ORBIT-7 has no nuclear reactor, no radioisotope generator and no fuel cells. The arrays produced 120 kW at the start of the mission and currently deliver 104 kW in sunlight.

Power is distributed on a 160 V DC main bus and a 28 V DC secondary bus. ORBIT-7 completes one orbit every 92 minutes and spends about 36 minutes of each orbit in eclipse. During eclipse, station loads are carried by the main lithium-ion battery assembly (MBA), which is recharged in sunlight.

Loads are grouped into three tiers. Tier 1 loads (life support, communications and the emergency beacon) are never shed. Tier 2 loads (thermal control heaters and pumps not required for Tier 1) are shed second. Tier 3 loads (science payloads, galley appliances and exercise equipment) are shed first. Science payload power is capped at 18 kW.

## [ORB-03] Emergency Batteries

The Emergency Battery Bank (EBB) is an independent 48 kWh battery located in the Hub. It is isolated from the main bus and supplies power only when the main battery assembly cannot.

The EBB minimum state of charge is 35%. When the EBB drops below 35%, the station enters Power Conservation Mode: all Tier 3 loads and then all Tier 2 loads are shed automatically. When the EBB drops below 15%, the station enters Survival Mode, in which only life support and the communications beacon remain powered.

From a full charge, the EBB can carry the Tier 1 loads for 14 hours. Recharging the EBB from 15% to full takes 6 hours in sunlight. The crew performs a capacity test of the EBB once every month.

## [ORB-04] Docking Procedures

ORBIT-7 has two docking ports: the Forward Port and the Nadir Port. The Nadir Port accepts vehicles up to 22,000 kg; the Forward Port accepts vehicles up to 14,000 kg.

Only one docking or undocking operation may take place at a time. Simultaneous docking of two vehicles is prohibited. A second arriving vehicle must wait at the hold point, 200 m from the station, until the first vehicle is hard-docked and its 45-minute leak check is complete.

Approaching vehicles must stay inside a 15-degree approach cone. Within the final 10 m, the closing speed must not exceed 0.1 m/s. Proximity communications use UHF.

Docking is not permitted while the EBB state of charge is below 50%, or while a Level 2 or higher thermal alarm is active.

## [ORB-05] Thermal Regulation

Heat is rejected through two independent coolant loops: the primary loop (ATCS-A) and the backup loop (ATCS-B). Each loop can carry the full station heat load on its own. Nominal cabin temperature is 18 to 27 °C.

A Level 1 thermal alarm is raised when cabin temperature reaches 28 °C. A Level 2 thermal alarm is raised at 32 °C.

If the backup loop is offline, the station may continue on the primary loop alone for a maximum of 72 hours. If the repair is not complete within 72 hours, the crew must shed Tier 3 loads and prepare for degraded operations.

If both loops fail, the station can rely on passive thermal control for at most 6 hours before avionics exceed their 45 °C limit.

## [ORB-06] Communications

The primary link is a Ka-band link through relay satellites, providing 300 Mbps downlink. The backup link is S-band, providing 2 Mbps for telemetry and voice. UHF is used for proximity operations with vehicles within 5 km of the station.

If there is no ground contact for 4 hours, the crew executes the COMM-LOS procedure: switch to S-band first, and if S-band also fails, activate the UHF emergency beacon. The emergency beacon is powered by the EBB.

## [ORB-07] Environmental Monitoring

Cabin sensors continuously monitor oxygen, carbon dioxide, humidity, particulates, pressure and ammonia. Nominal relative humidity is 40 to 60%. Nominal cabin pressure is 101.3 kPa. A pressure-leak alarm is raised if cabin pressure drops faster than 0.5 kPa per hour.

Ammonia is used in the external coolant loops and is toxic. If cabin ammonia exceeds 25 ppm, the crew must don masks immediately, isolate the affected module and move to the Hub, which is the station's safe haven.

Smoke detectors are installed in every module. Fires are fought with water-mist extinguishers, and ventilation in the affected module is switched off.

## [ORB-08] Error Codes

- E-104: OGA electrolysis cell over-temperature. The OGA shuts down automatically.
- E-211: EBB state of charge below 35%. Power Conservation Mode is active.
- E-212: EBB state of charge below 15%. Survival Mode is active.
- E-317: Docking port seal pressure mismatch. The docking attempt is aborted.
- E-402: Primary coolant loop (ATCS-A) pressure low.
- E-405: Both coolant loops degraded.
- E-509: Ka-band link lost for more than 10 minutes.
- E-610: Ammonia detected in the cabin atmosphere.

Error codes in the 900 range are not used on ORBIT-7.

## [ORB-09] Troubleshooting

OGA will not restart after E-104: wait 2 hours for the electrolysis cell to cool, confirm the cell temperature is below 40 °C, then attempt a restart. A maximum of 3 restart attempts is allowed in any 24-hour period. After the third failed attempt, stay on the reserve oxygen supply and notify ground control.

E-402 (primary coolant pressure low): transfer the heat load to the backup loop (ATCS-B) using panel TH-2, then inspect for an external ammonia leak, because a pressure drop can precede E-610.

E-317 (docking seal mismatch): the vehicle backs off to 30 m, the crew re-inspects the seal, and one retry is allowed. After a second failure, the vehicle returns to the 200 m hold point.

E-509 (Ka-band lost): follow the COMM-LOS procedure in the Communications section.

## [ORB-10] Version History and Operating Restrictions

This is revision 7.3 of the ORBIT-7 manual. ORBIT-7 replaced the earlier ORBIT-6 station. Several ORBIT-6 thresholds and procedures were changed for ORBIT-7. Legacy ORBIT-6 values are kept in the appendix for historical reference only and must never be applied to ORBIT-7.

Operating restrictions for ORBIT-7:
- The maximum crew is six. There are no exceptions, including during crew handover.
- Extravehicular activity (EVA, spacewalks) is not permitted during docking operations or while the EBB state of charge is below 50%.
- No more than two crew members may be on EVA at the same time.
- Science payload power is capped at 18 kW.

## [APX-0] Appendix A — ORBIT-6 Legacy Reference

Appendix A reproduces procedures and limits from the decommissioned ORBIT-6 station. It is retained for historical reference only. None of the values in Appendix A apply to ORBIT-7.

## [APX-1] Appendix A1 — ORBIT-6 Legacy: Emergency Battery Reserve

The emergency battery reserve threshold is 20%. When the emergency battery charge falls below the reserve threshold of 20%, non-essential loads are disconnected. A fully charged emergency battery bank powers essential loads for 9 hours.

## [APX-2] Appendix A2 — ORBIT-6 Legacy: Cooling Loops

Single-loop cooling operation without the backup cooling loop is permitted for up to 120 hours. The cabin thermal alarm is raised at 30 °C. The backup cooling system is restarted from panel TH-6.

## [APX-3] Appendix A3 — ORBIT-6 Legacy: Docking

Two vehicles may dock simultaneously using the dual-port docking mode. A vehicle waiting to dock holds at the hold point 150 m from the station. Within the final 10 m of the approach, closing speed must not exceed 0.2 m/s.

## [APX-4] Appendix A4 — ORBIT-6 Legacy: Reserve Oxygen

If oxygen generation fails, the reserve oxygen supply lasts 11 days for a crew of four. The reserve oxygen tanks are opened from valve panel LS-2.

## [APX-5] Appendix A5 — ORBIT-6 Legacy: Reactor Core Ejection

In an emergency, the reactor core is ejected as follows: insert the commander's key into the RX-EJECT switch, arm the switch, confirm the ejection on panel PWR-9, and evacuate to the Hub. The core is ejected automatically after a 60-second countdown. Fault code E-902 indicates a reactor coolant pump failure and is the most common reason for an emergency core ejection.
