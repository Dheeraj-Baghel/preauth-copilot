# Handwritten photograph extension

Reserved for manually written **synthetic** notes photographed by the user. Write the note from an invented scenario (or copy an existing fixture's invented facts by hand). Never use an actual patient chart, government ID, contact information, signature, or real provider letterhead. Check the background and remove photo EXIF/location metadata before sharing. The generator does not read or overwrite this folder.

Use `HW-001/HW-001_admission_note_p01.jpg`, `HW-001_admission_note_p02.jpg`, etc., under a unique `HW-NNN/` directory. Put one `truth.json` beside them. Enter the actual transcription with line breaks, the annotated printed facts, and 1-based page references. Record unreadable or absent facts explicitly as `null` rather than filling in a guess. Optionally link a generated admission using `paired_case_id`; copy the actual case facts and adjust truth if the handwritten content differs.

Example:

```json
{
  "schema_version": 1,
  "synthetic": true,
  "case_id": "HW-001",
  "paired_case_id": null,
  "documents": {
    "HW-001_admission_note_p01.jpg": {
      "type": "admission_note",
      "stage": "PRE_AUTH",
      "role": "hospital_submission",
      "page_count": 1,
      "transcription": "SPECIMEN\nVomiting since last night.\nNo home medicines reported.",
      "fields": {
        "history": {"page": 1, "value": "Vomiting since last night.", "printed": "Vomiting since last night."},
        "home_medications": {"page": 1, "value": "No home medicines reported.", "printed": "No home medicines reported."},
        "patient_name": {"page": 1, "value": null}
      }
    }
  }
}
```

These are supplemental OCR fixtures. A standalone photographed note has no adjudication or evidence about a policy/bill unless you supply a complete paired synthetic case.
