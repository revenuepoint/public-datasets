# US health care provider taxonomy codes

The Health Care Provider Taxonomy Code Set that the National Uniform Claim Committee (NUCC) maintains: one row for each 10-character code that names a provider's type and area of practice, with its grouping, classification, specialization, definition and display name.

| | |
|---|---|
| File | [us-provider-taxonomy.csv](us-provider-taxonomy.csv) |
| Rows | 883 |
| Edition | 26.1 |
| Source | [National Uniform Claim Committee: Health Care Provider Taxonomy Code Set](https://www.nucc.org/index.php/code-sets-mainmenu-41/provider-taxonomy-mainmenu-40) |
| License | Copyright American Medical Association. Commercial use, including sales or licensing, needs a license from nucc.org |
| Source updates | Twice a year, effective January 1 and July 1 |
| Last checked | 2026-11-29 |
| Key | `code` |

## Columns

| Column | Meaning |
|---|---|
| `code` | Ten-character taxonomy code: nine digits or capital letters, then X. |
| `grouping` | The broadest level of the code set, such as Allopathic & Osteopathic Physicians or Hospitals. |
| `classification` | The provider type within the grouping, such as Internal Medicine. |
| `specialization` | The area of practice within the classification, such as Cardiovascular Disease. Empty for a code that stands for the whole classification. |
| `definition` | NUCC's definition of the provider type. Paragraphs in a few definitions are separated by the HTML tag `<br/>`, as in the source. Empty for a few codes. |
| `notes` | NUCC's sources for the definition and its dated history of changes. Paragraphs are separated by the HTML tag `<br/>`, as in the source. Empty for many codes. |
| `display_name` | NUCC's short name for the code, such as Cardiovascular Disease Physician. |
| `section` | Individual or Non-Individual. Non-Individual holds organizations such as hospitals, agencies, laboratories and suppliers. The group practice codes 193200000X Multi-Specialty and 193400000X Single Specialty are filed under Individual. |

## Notes

- Every provider's record in NPPES, the National Plan and Provider Enumeration System that issues National Provider Identifiers (NPIs), lists one or more of these codes in its taxonomy field. Health care claims carry them to name the billing, rendering or referring provider's specialty.
- A code stands for a grouping, a classification within it and, when the specialization is filled, a specialization within that. 207RC0000X is the grouping Allopathic & Osteopathic Physicians, the classification Internal Medicine and the specialization Cardiovascular Disease, with the display name Cardiovascular Disease Physician. 207R00000X is Internal Medicine with no specialization.
- Definitions run to about 2,000 characters and notes to about 1,400, so a spreadsheet may show a long cell cut short. A CSV reader gets every character.
- The American Medical Association holds the copyright to the code set. NUCC's CSV page states that commercial use, including sales or licensing, needs a license obtained from nucc.org. This dataset is not in the public domain, unlike the government datasets in this repository.
- A version's number names the year and half in which it takes effect: 25.0 took effect January 1, 2025 and 26.1 July 1, 2026. NUCC sometimes keeps one version in effect for two periods: 25.1 covered July 2025 and January 2026, so there is no version 26.0.
- Rows are in code order. NUCC's file lists them by grouping.

## Use it

```
https://raw.githubusercontent.com/revenuepoint/public-datasets/main/datasets/us-provider-taxonomy/us-provider-taxonomy.csv
```

Replace `main` with a release tag to pin an edition.

## Built from

- https://www.nucc.org/images/stories/CSV/nucc_taxonomy_261.csv

The build is in [`pipeline/datasets/us_provider_taxonomy.py`](../../pipeline/datasets/us_provider_taxonomy.py). Rebuild it with `python -m pipeline build us-provider-taxonomy`.
