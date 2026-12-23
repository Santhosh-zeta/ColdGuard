# ColdGuard user guide

**For ANMs, cold-chain officers and PHC staff**

> [!WARNING]
> ColdGuard is a **research prototype**, not a certified medical device. Use it to support a decision, not to make one. Always follow your programme's SOPs, check the Vaccine Vial Monitor (VVM), and ask your District Cold Chain Officer when you are unsure.

---

## What ColdGuard does

After a temperature alarm, a power cut or a transport delay, ColdGuard reads the temperature log and estimates how much potency the vaccine has lost. It then gives one of three recommendations and explains why. Instead of "the temperature went above 8 °C, so discard", it tells you how likely it is that the vaccine is still above its minimum potency.

---

## Step 1: Open ColdGuard

**Web app.** Open the address your district or IT team gave you. To run it on your own computer, see [Web app](../README.md#web-app) in the README; it then opens in your browser at `http://localhost:8501`.

**Mobile app (Android).** Open the ColdGuard app. It works without internet. Tap the language button at the top to switch between English, हिन्दी, தமிழ், বাংলা, తెలుగు, ಕನ್ನಡ and ଓଡ଼ିଆ.

---

## Step 2: Choose the vaccine

Pick the vaccine from the list:

| Code | Vaccine | Damaged by freezing? |
|------|---------|:--------------------:|
| DPT | Diphtheria-Pertussis-Tetanus | Yes |
| OPV | Oral Polio Vaccine | No |
| MMR | Measles-Mumps-Rubella | No |
| BCG | Bacillus Calmette-Guérin | No |
| HepB | Hepatitis B | Yes |
| IPV | Inactivated Polio Vaccine | Yes |
| Rotavirus | Rotavirus Vaccine | No |
| PCV | Pneumococcal Conjugate Vaccine | Yes |
| YF | Yellow Fever Vaccine | No |
| JE | Japanese Encephalitis Vaccine | No |
| Typhoid | Typhoid (Vi Polysaccharide) Vaccine | Yes |
| MenA | Meningitis A Conjugate Vaccine | Yes |

If your vaccine is not in the list, ColdGuard cannot assess it yet.

The web app also lets you set the **initial potency** (leave it at 100% unless you know the batch started lower) and the number of **Monte Carlo samples** (more is slightly more precise but slower; the default is fine).

---

## Step 3: Enter the temperature log

**Option A: upload a CSV file (web app).** Export the log from your data logger as CSV and upload it. The file needs:

- a time column called `timestamp` (or `time`, `datetime`), with dates like `2024-09-01 08:00:00` or Unix seconds;
- a temperature column in °C called `temperature_celsius` (or any name containing `temp`).

```
timestamp,temperature_celsius
2024-09-01 08:00:00,4.2
2024-09-01 09:00:00,4.1
2024-09-01 10:00:00,8.1
```

Readings must be in time order with no repeated times. Use every reading the logger has, not only the alarm period: the readings before and after matter too.

**Option B: type the readings in.** In the web app choose **Enter readings manually**, set the start date and time, the interval between readings and how many readings you have, then type each temperature. In the mobile app tap **Add Reading** for each row and enter the time and the temperature in °C. You need at least two readings.

**Option C: scan the logger (mobile app).** Tap **Scan Logger** and point the camera at the logger's QR code. If the code carries the log, the readings are filled in for you; check them before you continue.

---

## Step 4: Run the analysis

Press **Analyse vaccine potency** (web) or **Analyse Potency** (mobile). The result appears within a few seconds.

---

## Step 5: Read the result

### The decision

A coloured banner shows one of three recommendations. ColdGuard works out the probability that the vaccine is still at or above its minimum potency (80% for most vaccines, 67% for OPV):

| Banner | Probability | What to do |
|--------|-------------|------------|
| **USE** (green) | more than 90% | The vaccine very likely still has enough potency. Use it if the VVM and your SOPs also allow it. |
| **INVESTIGATE** (amber) | between 70% and 90% | ColdGuard is not sure. Keep the vials aside and contact your District Cold Chain Officer before using them. |
| **DISCARD** (red) | 70% or less | Potency is likely below the minimum. Do not administer. Follow your programme's discard procedure. |

If the log has a gap of more than 24 hours with no readings, ColdGuard will not show USE, because something may have happened during the gap. You will see INVESTIGATE with a note about the gap.

### The potency estimate

You will see a percentage and a range, for example:

> **Potency 99.8% (90% CI: 99.2% to 100.0%)**

This means ColdGuard's best estimate is that the vaccine keeps 99.8% of its original potency, and it is 90% sure that the true value lies between 99.2% and 100.0%. A wide range means more uncertainty.

### The explanation

A short paragraph says what caused most of the loss and what to do. For the demo log in `data/raw/demo_dpt_power_outage.csv` it reads:

> *"ColdGuard estimates DPT (Diphtheria-Pertussis-Tetanus) potency at 99.8% (90% CI: 99.2–100.0%). The minimum acceptable potency for this vaccine is 80%. The primary source of degradation was: Mild elevated temperature (14.3°C for 1.0 h), accounting for 8.7% of total degradation. ... The batch may be used if no other concerns apply (check VVM status)."*

### Warnings and details (web app)

- **Data Quality Warnings** opens automatically if there is a problem with the log, such as a gap of more than 4 hours or a reading outside −30 to 60 °C.
- **Segment Degradation Attribution** shows which periods caused the most potency loss.
- **WHO Mean Kinetic Temperature (MKT)** shows the single temperature that would have caused the same loss.

---

## Freeze-sensitive vaccines

DPT, HepB, IPV, PCV, Typhoid and MenA are damaged by freezing, and freeze damage cannot be undone. If any reading is below 0 °C, ColdGuard reports a freeze event and, for these vaccines, includes freeze damage in the estimate. If the vaccine may have frozen, follow your programme's procedure (for example the shake test, if your SOP uses it) and inform your supervisor, whatever ColdGuard says.

---

## Saving the result

In the web app, press **Download PDF Report** (or **Download JSON report**) and keep the file with your cold-chain records. Each report has an **audit hash**, a code that changes if the result is altered, so a supervisor can check the report has not been edited.

---

## Frequently asked questions

**The VVM has changed colour. Should I discard?**
Follow your programme's VVM rules first: a VVM past its discard point means discard. ColdGuard adds information from the temperature log; it does not override the VVM.

**My logger has a gap in readings. What happens?**
ColdGuard warns about gaps longer than 4 hours. A gap makes the result less certain, and a gap longer than 24 hours prevents a USE result.

**Does ColdGuard need internet?**
The mobile app works fully offline. The web app needs a connection to the computer or server that runs it, but not to the internet.

**Will I get the same answer if I run the same log again?**
In the web app, yes: the same log gives the same result. The mobile app can differ by a fraction of a percent between runs.

**Who should I contact with questions about a result?**
Your District Cold Chain Officer. Show them the ColdGuard report.

**I found a mistake in the app or a translation.**
Please tell us through the [issue forms](https://github.com/Santhosh-zeta/ColdGuard/issues/new/choose) (do not include patient or facility details), or ask in [Discussions](https://github.com/Santhosh-zeta/ColdGuard/discussions).

---

## Important notice

ColdGuard gives decision support based on published kinetic models and parameter ranges. Part of its validation data is synthetic, and it has not been tested in the field. It does not replace your SOPs, the VVM or the judgement of a qualified cold-chain officer. When in doubt, and always for an INVESTIGATE result, consult your District Cold Chain Officer before administering the vaccine.
