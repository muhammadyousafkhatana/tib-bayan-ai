# TIB BAYAAN AI — Printed Prescription Reader (limited first release)

## What this release supports

- Printed prescriptions in PDF, JPG or PNG.
- OCR transcription of medicine names, visible strength/form, and nearby written directions.
- Exact generic-ingredient + strength + dosage-form matching against the small curated catalogue in `data/medicine_catalog.json`.
- General approved-use summaries from the linked DRAP Summary of Product Characteristics (SmPC) record, when an exact generic formulation match exists.
- English, Urdu and Roman Urdu plain-language use summaries for the four curated generic formulations.
- CSV/JSON exports without internal OCR confidence/debug fields.

## Important limits

1. This is not handwriting recognition. Handwritten or unclear prescriptions must be checked by a pharmacist.
2. Brand names are not guessed. The initial catalogue contains generic formulation records only; it does not confirm the prescription's brand or registration number.
3. If generic ingredient, strength and dosage form do not all match exactly, the app does not state a medicine use. It asks the user to confirm with a pharmacist and links to DRAP's Registered Drugs Index.
4. The app does not calculate or recommend a dose, frequency, route, or duration. It only transcribes nearby directions as OCR text and explicitly asks the user to verify them with the prescriber/pharmacist.
5. DRAP product information is official source material, but the local catalogue entries are marked `official_source_unreviewed`; they have not been independently reviewed by a clinician or pharmacist for this application.
6. A listed approved indication does not explain why a prescriber chose a medicine for a particular person.
7. Do not use identifiable patient prescriptions for public demonstrations. Do not upload images containing names, CNICs, phone numbers or addresses to the public service.

## Curated official records included

- Amoxicillin 500 mg hard capsule: https://eapp.dra.gov.pk/smpcView.php?application_trackingNumber=9JM-P6S-BDQB
- Amoxicillin 125 mg/5 ml oral suspension: https://eapp.dra.gov.pk/smpcView.php?application_trackingNumber=8GU-9VQ-4LVJ
- Paracetamol 500 mg tablet: https://eapp.dra.gov.pk/smpcView.php?application_trackingNumber=4U6-J4R-EJR5
- Paracetamol 160 mg/5 ml oral suspension: https://eapp.dra.gov.pk/smpcView.php?application_trackingNumber=Y6G-WD5-TLV7

The linked DRAP pages are generic formulation references. The indexed snippets/pages available to this project did not establish the marketed brand and registration number, so those details are not claimed.

## Install the patch

From the project root with `.venv313` active:

```bash
cp /path/to/patch/app.py app.py
cp /path/to/patch/modules/prescription_analyzer.py modules/
mkdir -p data tests
cp /path/to/patch/data/medicine_catalog.json data/
cp /path/to/patch/tests/test_prescription_analyzer.py tests/
cp /path/to/patch/tests/test_knowledge_documents.py tests/
```

No new Python package is required. No FAISS rebuild is required because the separate local medicine catalogue is read directly and is not part of the CBC FAISS index.

## Tests

```bash
python -m compileall -q app.py modules tests
python -m unittest discover -s tests -v
```

## Updating the catalogue safely

Only add a record after checking an exact DRAP SmPC/PIL page. Keep `generic_name`, `strength`, and `dosage_form` exact. Add the official source URL, the approved-use summary, and set `review_status` to `official_source_unreviewed` until an appropriately qualified reviewer has checked the entry. Do not populate dose recommendations in the app. Do not infer brand aliases from similar spelling.
