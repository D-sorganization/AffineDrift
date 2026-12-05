# PDF Publication Cross-Check

This targeted parent review extracted text from all six checked-in Geometry of Motion `main.pdf` files with pypdf. It is a terminology/edition check, not a visual typesetting review, full proof audit of 707 PDF pages, or confirmation of the live deployment. Source reading and independent mathematics are reported separately. PDF pages below are one-based physical PDF indices, not printed chapter page numbers.

## Additional PDF Evidence for GOM-02

All six PDFs define ZVCF in their notation lists as instantaneous acceleration with **velocity and declared control set to zero**. The canonical current site instead reserves ZVCF for the input acceleration `M^-1 tau`. This is the same inconsistency class as GOM-02, not six independent dynamics defects.

| Checked-In PDF | Pages | Representative PDF Pages | SHA-256 |
|---|---:|---|---|
| `articles/The_Geometry_of_Motion/Volume_0/main.pdf` | 234 | 16, 224 | `45ef90cf68778aeaf8a1cc3bc59e28838039c1fdfde800bd096c3955f1018a84` |
| `articles/The_Geometry_of_Motion/Volume_I/main.pdf` | 152 | 14, 103, 112 | `0f30500f3dd91811dcee80a2eb23f10270771430ac5fe1f22fb931dc3c49802c` |
| `articles/The_Geometry_of_Motion/Volume_II/main.pdf` | 103 | 11, 100 | `de1bdc4782f158fdbd47bbe2765ae9cec47c28b87402bd0d68c8fbaa52c036b8` |
| `articles/The_Geometry_of_Motion/Volume_III/main.pdf` | 79 | 9 | `2b939e306acd8429e76d5392fdd80046495179d10e5e061a9ed8bb7564c0b26e` |
| `articles/The_Geometry_of_Motion/Volume_IV/main.pdf` | 84 | 9 | `fef03312d7a8735a743d1d63e048a3b5f678b5820ef4289711f500c8368d634c` |
| `articles/The_Geometry_of_Motion/Volume_V/main.pdf` | 55 | 8 | `ebf5c9d9f4b8528f6974562a15c82263ffb0a669d26157e709872b62064c623b` |

Volume I PDF page 103 (section 8.3.2) explicitly names the zero-input gravity baseline `a_ZVCF = a_0(q,0) = -M(q)^-1 g_q(q)`. Volume 0 page 224 and Volume II page 100 likewise call `-M^-1 h(q,0,z_0;p)` ZVCF in their glossaries. Volume I page 112 uses zero-input and control-preserved ZVCF in an exercise. These are actual extracted PDF statements, beyond the earlier source-only comparison.

The test is reproducible with `PdfReader(path).pages[index].extract_text()`, searching for `ZVCF`. Mathematical typography can extract imperfectly; the adjacent prose independently establishes the conflicting intervention. Stored hashes identify the exact reviewed files. Check each public link’s pinned revision against these bytes before assigning the observation to a live served edition. A corrected source equation alone does not update an already-generated PDF.

## Correction and Limits

Retain historical edition provenance, publish an erratum at the linked book route, and regenerate revised manuscript PDFs with consistent baseline/control/reset terminology. Existing mathematical caveats and qualification boundaries must remain. Verify the public rendered link destinations after publication. No recommendation here treats static inverse-dynamics holding torque as an acceleration or equates a retained-load baseline with a pure control increment.
