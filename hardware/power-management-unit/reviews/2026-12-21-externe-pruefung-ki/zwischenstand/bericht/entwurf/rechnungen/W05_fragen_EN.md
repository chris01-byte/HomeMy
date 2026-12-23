# Fragen an die Hersteller (Englisch, ohne Projektangaben)

Stand 2026-12-22. Zum Einfügen in ein Forum oder in eine Anfrage an den Hersteller. Die Texte nennen nur Bausteine, Schaltungswerte und Messbedingungen. Bitte keine Angaben zum Gerät, zum Namen des Projekts, zu Schaltplänen oder Bildern der Platine hinzufügen; das Forum ist öffentlich.

Rang: **A** = Antwort kann eine Layoutänderung ersparen oder verlangen, **B** = Antwort ändert nur Bestückung oder Bewertung, **C** = Ergänzung. Die Nummern stehen in `W05_ic_verhalten.csv`, Spalte `entscheidung_durch`.

## Texas Instruments, LM74930-Q1 (data sheet SNOSDF6)

**TI-1 (A) — VS dip below the POR threshold.**
> VS is tied directly to the input rail (no series resistor, 100 nF). During a hard output short VS can collapse to about 1 V for 1 µs to 20 µs and then recover. (a) Does the VS POR comparator have a deglitch time? Please give min/typ/max. (b) Section 7.3 states that a VS power cycle below V(VS_PORF) resets a latched OCP/SCP fault (100 kΩ across the TMR capacitor). Is there a minimum time for this reset? (c) Is FLT pulled low at any time before, during or after such a dip? For how long? (d) After recovery, does HGATE turn on again without toggling EN, and after which delay?

**TI-2 (B) — EN falling deglitch.**
> The LM7480-Q1 data sheet specifies 8.1 µs (typ) from EN/UVLO falling to DGATE falling, and the LM74912Q1EVM user's guide (Figures 3-4 and 3-5) shows about 6 µs to 7 µs. The LM74930-Q1 data sheet gives no value. What are the min/typ/max delays from EN falling below V(ENF) to HGATE and DGATE turn-off? Is a 3 µs low pulse on EN ignored under all conditions? Which sink current discharges HGATE after EN goes low? Does MODE falling together with EN change anything?

**TI-3 (B) — FLT state.**
> What is the state of FLT (a) while EN is below V(ENF), (b) from EN rising until HGATE turns on, (c) if UVLO has never been satisfied since power-up? Can FLT show a short low pulse at wake-up?

**TI-4 (A) — Negative transients.**
> (a) VS, CS+, CS–, ISCP and C are rated –1 V. Is there an allowance for short pulses, for example –10 V open-circuit with 5 A available for 0.5 µs, or a maximum injected current and charge per pin? If not, which external clamp do you recommend when CS+, CS– and ISCP must stay connected to a shunt in the battery line? (b) CS+ to CS– is rated ±0.3 V. The shunt inductance (about 1.5 nH) produces spikes of 0.7 V to 2 V for less than 0.5 µs at turn-off. Is this acceptable with 50 Ω in series with CS+ and at most 40 mA? Is a 22 nF differential capacitor allowed at the amplifier input? (c) Can the internal driver itself pull HGATE below OUT or DGATE below A by more than 0.3 V during a fast turn-off?

**TI-5 (A) — Reverse-current comparator with small overdrive.**
> t(DGATE_OFF) is specified for a step from +30 mV to –100 mV with 10 nF. What is the delay when V(A)–V(C) falls slowly, about –5 mV/µs, and reaches only 5 mV to 10 mV beyond the –10.5 mV threshold? The gate load is 72 nF (three MOSFETs). A curve of delay versus overdrive would be ideal.

**TI-6 (B) — Overcurrent accuracy at 40 mV.**
> The current-sense accuracy is specified for 6 mV to 30 mV at VS = 12 V. What accuracy can be expected for the ILIM threshold at 40 mV sense voltage and 28 V to 42 V common mode? V(SNS_TH) has separate rising and falling values. Does the TMR capacitor keep charging until the falling threshold is crossed? What is the gain error of the ILIM mirror compared with IMON?

**TI-7 (C) — DGATE regulation stability.**
> Is there a limit for total gate capacitance and gate trace length for stable 10.4 mV regulation? The case of interest is 72 nF (three parallel MOSFETs) with up to 100 mm of trace and 10 Ω per gate.

**TI-8 (B) — OV comparator state at start-up.**
> If the OV pin voltage already lies between the falling and the rising threshold when EN goes high, does HGATE turn on?

**TI-9 (B) — Short-circuit comparator.**
> Is t(SCP_DLY) = 3.5 µs/5.5 µs a propagation delay or a deglitch time? Is there a blind time when CS– falls through 3 V during the event and the device changes from HV_SCP to LV_SCP?

**TI-10 (C) — TMR discharge.** (also for TPS48110-Q1)
> What is the on-resistance of the internal switch that discharges the TMR capacitor?

**TI-11 (A) — Resistor in series with VS.**
> For a 28 V to 42 V supply, what is the maximum series resistor between supply and VS (with 1 µF to ground) that guarantees start-up over temperature? Forum thread 1662851 reports no start above about 32 V with 2.5 kΩ and 1 µF, and start at only 8 V to 25 V with 10 kΩ. What current does VS draw at 3 V during wake-up? Is it acceptable that VS stays at 42 V for some milliseconds while A, C, OUT, CS+, CS– and ISCP are pulled to 0 V by an output short?

## Texas Instruments, TPS48110-Q1 (data sheet SLUSEE5E)

**TI-12 (A) — SRC pin open.**
> SFFS364, Table 4-3, states for SRC open: "The external FET does turn OFF as the FET's source got disconnected from the internal pulldown driver." The corresponding tables for TPS1211x-Q1, TPS1213-Q1, TPS1214-Q1, TPS4810-Q1 and TPS12100-Q1 state "does not turn OFF". Which one is correct for TPS48110-Q1 if SRC opens while the FET is on and INP then goes low? How long does turn-off take?

**TI-13 (A) — Internal return path from SRC to GND.**
> Figure 9-2 (INP = GND) shows that the output rises by less than 1 V while the 100 µA charge pump charges CBST. (a) Is there an internal path from SRC to GND, and is it active only while the charge pump runs? (b) What is V(SRC) if SRC and the lower end of CBST are disconnected from the output? (c) What current can this path sink at V(SRC) = 42 V? (d) Does the BST quiescent current return to SRC or to GND?

**TI-14 (B) — PD without bootstrap supply.**
> Does PD still pull the gate to SRC when V(BST–SRC) is below V(BST_UVLOF), or when BST and SRC are shorted? What is the off-state leakage of PD at 12 V?

**TI-15 (B) — SRC below –30 V.**
> Turn-off of an output short with cable inductance can pull SRC to about –50 V for 100 ns. Is a pulse allowance available, or a maximum injected current?

**TI-16 (B) — 60 V/µs limit.**
> Revision E adds "Voltage slew rate on drain side input pins (VS, CS+, CS–, ISCP): 60 V/µs". Does it apply to rising and falling edges? Over which time window is it measured? Does it apply to single events such as the turn-off of an output short? Is a series resistor at CS– and ISCP sufficient to meet it?

**TI-17 (C) — VS below CS+/CS–.**
> Is operation allowed with VS several volts below CS+ and CS– (for example 5 V, caused by a voltage drop in the 100 Ω VS filter)?

**TI-18 (B) — tSC.**
> Is tSC (4 µs typ, 5 µs max) a propagation delay or a deglitch time? What is the minimum value? Is there an analog filter in front of the comparator?

**TI-19 (B) — FLT_I pulse width.**
> After a short-circuit trip, INP is pulled low by external logic within less than 1 µs. The data sheet gives 260 µs (typ) for FLT_I de-assertion. What are the minimum and maximum values?

## Texas Instruments, TPS26631 (data sheet SLVSE94G)

**TI-20 (A) — Fast-trip turn-off.**
> No external blocking FET, IN and IN_SYS connected, 42 V from a stiff bus. For an output short with 0.15 µH to 1 µH loop inductance: (a) At which current does the internal FET turn off, and what is its saturation current? (b) What is the current fall time (min/typ)? The TPS2663-166EVM user's guide, Figure 7, suggests about 0.3 µs at 50 A. (c) Which input capacitance and TVS do you recommend directly at the IN pins for 60 nH of supply inductance? (d) The fast trip can also occur without a short, when a supply step of 10 V to 15 V charges 470 µF at the output with 20 A to 50 A. Are the turn-off time and the following pause the same in this case?

**TI-21 (A) — Time until current flows again.**
> Section 8.3.7.2 says the FET is held off "for only a few microseconds, after which the device turns back on slowly". Figure 8-16 shows about 0.7 ms until current flows again. What is this time if the overload has disappeared and the output is still at 35 V to 42 V? Does it depend on dVdT, PGTH or load?

**TI-22 (B) — Reverse current without blocking FET.**
> What pulse current from OUT to IN is allowed through the internal FET and its body diode, for example 120 A for 10 µs and 50 A for 25 µs, single event and repeated?

**TI-23 (A) — IN above 67 V for less than 1 µs.**
> The rating is 67 V, or 75 V for 10 ms at 25 °C. Is there an allowance for 100 ns to 300 ns pulses at fast trip, for example 80 V? Does the internal FET avalanche, and with which energy?

## Texas Instruments, other parts

**TI-24 (C) — TLV1117LV33.** What is the output voltage if the GND pin opens while 5 V is applied and the load is 20 mA to 200 mA?

**TI-25 (C) — TPS3808G01.** From which VDD does RESET actively pull low with a 10 kΩ pull-up to VDD (typical and worst case)?

**TI-26 (C) — LM339B.** Which die is currently shipped? Is the output low when both inputs are above the input voltage range (SNOAA35F, Table 3-1)?

**TI-27 (C) — TPS7A4001.** What are the UVLO thresholds (falling and rising)? Which reverse current from OUT to IN is allowed during a collapse of the input?

**TI-28 (C) — TPS3431.** What happens if CWD is shorted to GND or loaded with 1 MΩ to GND after power-up? Is the watchdog then disabled without indication?

## Analog Devices, LTC2954-1 (data sheet 2954fb)

**A-1 (B) — Pushbutton during the lockout and blanking times.**
> (a) PB goes low during the 200 ms to 325 ms enable lockout time and stays low. Does the part start the turn-on debounce when the lockout ends, or does it need a new high-to-low transition? (b) PB is held low from turn-on until after the 512 ms blanking time. Page 11 says the release is debounced for 32 ms and that a high-to-low transition starts the power-down timer. Is it correct that a button held continuously from turn-on never forces a power-down? (c) Does an interruption of PB of 1 ms to 26 ms during the PDT period reset the PDT counter?

**A-2 (C) — Low supply.**
> What is the state of EN for VIN between 2.2 V and 2.7 V, and does a dip of VIN to 2.4 V for 10 ms reset the part?

## Bourns, PTVS1-043C-H

**B-1 (A) — Foldback (holding) voltage.**
> The V-I characteristic in the data sheet shows a foldback after breakdown. The part protects a DC supply of up to 42.0 V, with 40 mΩ source resistance and no fuse faster than 1 s. (a) What is the minimum voltage across the device after breakdown for currents from 0.1 A to 100 A, over –10 °C to +85 °C? (b) Is it guaranteed that the device returns to its blocking state with 42.5 V DC applied? (c) What is the holding current?

**B-2 (B) — Clamping voltage.**
> What are the maximum clamping voltages at 10 A, 30 A and 100 A (10 µs)? The data sheet gives only 56 V typical at 1 kA.

**B-3 (C) — Leakage and repetition.**
> What is the maximum leakage current at 43 V and 60 °C, 85 °C and 125 °C? How many pulses of 10 A to 30 A with 0.5 mJ are allowed over lifetime?

**B-4 (C) — Tape orientation.**
> In which direction do the narrow and the wide terminal lie in the tape (EIA-481)?

## Espressif, ESP32-S3-WROOM-1-N8

**E-1 (B) — ADC pins during chip start.**
> The ESP32-S3 Hardware Design Guidelines v1.9 require that ADC pins stay at or below 1.4 V or at or above 2.0 V during the first 5 ms after CHIP_PU reaches 0.75 × VDD. (a) Does this apply to the ESP32-S3-WROOM-1-N8 module and to all chip revisions? (b) What happens otherwise, and at which rate? Does the chip recover with a new CHIP_PU pulse? (c) Does it also apply to core reset, CPU reset and brown-out reset? (d) Does it matter how many pins are affected?

**E-2 (C) — GPIO levels after a CPU reset.**
> Do GPIO11 to GPIO14 keep their output level through a CPU reset caused by esp_restart() or a panic (ESP-IDF v5.5), including ROM code and second-stage bootloader?

**E-3 (C) — Values over temperature.**
> What are VIH, VIL, input leakage and internal pull-up resistance between –10 °C and +85 °C? What is the total error of ADC1 after calibration in this range?

**E-4 (C) — Flash.**
> Which flash device is fitted, and what are the typical and maximum 4 KB sector erase times over temperature and lifetime?

## Weitere Hersteller (wahlweise)

**N-1 (B) — Nexperia, PSMN1R0-100ASF and PSMN1R4-100ASE.** What VGS(th) spread can be expected between parts of the same reel (6-sigma)? AN50005 reports 0.25 V for consecutive BUK7S1R5-40H devices. Are SOA curves available for a mounting-base temperature of 100 °C? What is the typical drain-source resistance after a thermal failure?

**T-1 (B) — TDK, C2012X5R0J476M.** What insulation resistance can be guaranteed at 0.8 V DC and 60 °C or 85 °C, new and after 1000 h?

**C-1 (C) — Nippon Chemi-Con, EKYC101ELL471MK35S.** Is a reverse voltage of 2 V to 6 V for 0.1 ms to 0.5 ms allowed for a few events? What capacitance loss results from 365 000 charge/discharge cycles with 42 V swing through more than 100 mΩ?
