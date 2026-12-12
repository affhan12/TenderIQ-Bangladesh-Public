# Experiment: feature importance of the domain model (23 Nov 2026)

**Method.** The Linear SVC weights of the 5,000-feature experiment model (notebook Part 13, original STEP 38) were
read per domain: positive weights push a tender towards a domain, negative weights away from it.

**Findings.**

* For most domains the strongest words make sense: Medical Equipment — *microscope, autoclave, ventilator, ecg*;
  Pharmaceuticals — *medicines, vaccines, syringe, bandage*; Industrial Machinery — *lathe, milling, drilling
  machine*; Construction — *road, earthwork, building repair*.
* **80 of the 147 strongest features (54%) are exactly the search keywords used to collect the data.** The domain
  label of a tender is the keyword group whose e-GP search found it (`category = f"{category_name} -
  {portal_category}"` in the scraper), so the model largely learns to reproduce the keyword search.
* The e-GP search also matches inside words, which created wrong labels that the model then learned:

| Unusual feature | Domain | Caused by the keyword |
|---|---|---|
| sherpur, meherpur | Software | "erp" |
| transmission, commissioning | Software | "mis" |
| business | Vehicles & Transportation | "bus" |
| carpeting | Vehicles & Transportation | "car" |
| recruitment | IT Services | "it" |
| switchyard | Hardware | "switch" |

**Consequences.** Reported scores measure agreement with the keyword-based labels, so real accuracy may be lower,
mostly for IT Services and Software (short keywords). The released model and the backend keyword rules are
documented with this limitation; manually verified labels (notebook Part 14) are the better test set for future work.
