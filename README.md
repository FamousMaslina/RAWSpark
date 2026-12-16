# RAWSpark for the Olympus C-2

**RAWSpark V0.1.2 Build 0004 adds [EXSpark Core V0.11](https://github.com/FamousMaslina/EXSpark/releases/tag/fw-v2.4-core-v0.11) support.** Convert any completed Olympus C-2 RAW slot into a 16-bit grayscale or experimental color linear DNG. The Windows app and CLI also accept captures from Core V0.8 and V0.10.

The f/9.1 stop in EXSpark can appear as **f/9.0** in the camera files. This update preserves the aperture recorded in the RAW header, including code 90. Shutter time is carried into the DNG as well. Keep the matching JPEG for ISO and capture time, which EXR1 omits.

> [!WARNING]
> **Taking another photo after RAW slot 4 may overwrite a RAW file.** Back up all BIN files and matching JPEGs before shooting again or flushing slots.

[**Download V0.1.2 Build 0004 for Windows x64**](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1.2-b0004/RAWSpark-V0.1.2-b0004.zip) | [Release and checksums](https://github.com/FamousMaslina/RAWSpark/releases/tag/V0.1.2-b0004) | [Run from source](DEVELOPMENT.md)

## One exposure, four views

An Olympus C-2 photographed a Fujifilm FinePix, a box of instax mini film and a Canon PowerShot A620 at **ISO 400, 1/25 s, f/2.8**, flash off. The JPEG is `P1010012.JPG`. This earlier Core V0.10 example includes two unedited previews from the [RAWSpark V0.1.2](https://github.com/FamousMaslina/RAWSpark/releases/tag/V0.1.2-b0004) DNGs made from `RAW0003.BIN`. The final image is the color conversion edited in Lightroom Classic 12.3.

| 1. Olympus JPEG | 2. Grayscale RAW, unedited |
| :---: | :---: |
| <img src="examples/P1010012.JPG" alt="Olympus JPEG of the FinePix, instax box and PowerShot" width="360"> | <img src="examples/RAW0003-grayscale.png" alt="Unedited grayscale DNG preview of the same exposure" width="360"> |
| **3. Color RAW, unedited** | **4. Color RAW, edited in Lightroom** |
| <img src="examples/RAW0003-color.png" alt="Unedited color DNG preview" width="360"> | <img src="examples/RAW0003-lightroom.jpg" alt="Lightroom edit of the color DNG" width="360"> |

Download the original conversions to compare at full resolution. [Grayscale DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1.2-b0004/RAW0003-grayscale.dng) | [Color DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1.2-b0004/RAW0003-color.dng)

## One exposure, two DNGs

| Grayscale | Experimental color |
| :---: | :---: |
| ![Grayscale DNG preview of a laptop on textured fabric](examples/RAW0001-grayscale.png) | ![Color DNG preview with warm fabric and red and green laptop stickers](examples/RAW0001-color.png) |
| [Download grayscale DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1-b0001/RAW0001-grayscale.dng) | [Download color DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1-b0001/RAW0001-color.dng) |

These are the previews embedded in the two [example files](examples/). Both laptop previews came from the [first EXSpark camera capture](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.2-build1-core-v0.8/evidence/camera.json), taken at **1/2 s and f/2.8**. Open either DNG in a raw editor to explore the full image without needing the camera.

Look at the stickers near the lower right of the keyboard. In grayscale, their brightness comes from all four sensor filters. In color, RS uses differences between the cyan, magenta, yellow and green measurements to recover the red and green patches. The camera JPEG plays no part in either conversion.

## Windows x64

Extract the entire `RAWSpark-V0.1.2-b0004.zip` archive. Keep `_internal` beside both executables. No Python installation is needed.

1. Copy a completed **RAW0001.BIN** through **RAW0004.BIN** to a new folder on the PC. Keep the original and its camera JPEG.
2. Open **RAWSpark.exe**. Select the local BIN and an output folder.
3. Choose **Grayscale**, **Color** or **Both** and click **Convert**. Both is the default.
4. Import the resulting DNGs into the editor. If highlights look dark in a reader that ignores baseline exposure, try +1 EV on the color file.

| Choice | Output for RAW0001.BIN |
| --- | --- |
| Grayscale | `RAW0001-grayscale.dng` with a single monochrome channel |
| Color | `RAW0001-color.dng` with three reconstructed color channels |
| Both | Two separate files |

**Keep the original BIN.** The DNGs contain reconstructed pixels and a thumbnail. They do not embed the original sensor mosaic. Color is experimental. White balance and the RGB conversion are estimates, so colors may shift and edges may look soft. Hot pixels, noise and clipping can remain visible.

## Command line

From the extracted folder in PowerShell, run any one of these examples.

```powershell
.\rs.exe "C:\Photos\Shot 01\RAW0001.BIN" --mode both --output "C:\Photos\DNG"
.\rs.exe "C:\Photos\Shot 02\RAW0001.BIN" -m grayscale
.\rs.exe "C:\Photos\Shot 03\RAW0001.BIN" -m color
.\rs.exe --version
```

Omit `--output` to save beside the input. Existing files are never replaced. Repeated camera filenames need separate output folders or a renamed local BIN. The CLI prints the paths on success and returns a nonzero exit code on error. Both interfaces validate length, the EXR1 header, the layout, Core body CRC and both capture checksums. Blank EXB1 slots, flushed EXF1 slots, partial files, JPEGs and individual fields are unsupported.

## Image handling

RS reads 1,616 samples per row, ten bits each, and skips 28 trailing bytes. It interleaves 602 A rows and 601 B rows starting with A. It stores all 1,616 × 1,203 reconstructed pixels and suggests a 1,600 × 1,200 crop at (8, 3). The field order and crop are estimates based on RAW-01. Readers that ignore the crop may show the full image.

RS interpolates yellow/cyan and green/magenta planes. Grayscale averages all four. Color adapts Olympus statistics coefficients, normalizes against the Diag4 white sample, applies limited automatic white balance and restores luminance detail after smoothing chroma. It stores approximate linear sRGB with a D65 matrix and one stop of highlight headroom. Values beyond the encoding range are clipped. The 16-bit container preserves interpolation precision from a ten-bit input.

The DNG includes a 320 × 240 preview, a raw image digest and shutter and aperture when available. The capture header supplies neither ISO nor capture time. RS leaves those fields unset. See [Adobe's explanation of linear DNG](https://helpx.adobe.com/camera-raw/desktop/dng-and-file-formats/adobe-dng-converter.html) and the [DNG specification](https://www.adobe.com/support/downloads/dng/dng_sdk.html).

## Validation

RAWSpark checks the layout, Core body CRC, header CRC and payload CRC. The supported Core identifiers are V0.8 (`6DDA2F53`), V0.10 (`A2369616`) and V0.11 (`656C5BC7`). Empty and flushed slots are rejected.

Nine regression tests passed. The packaged CLI was checked with five physical C-2 captures from V0.8 and V0.10 and four synthetic V0.11 cases, including a frame written by the emulated Core. LibRaw decoded all 18 DNGs. [Build and test details](DEVELOPMENT.md)
