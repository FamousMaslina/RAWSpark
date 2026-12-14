# RAWSpark (RS)

Turn a 10-bit RAW capture from an **Olympus C-2 / D-230** running [EXSpark](https://github.com/FamousMaslina/EXSpark) into an editable, 16-bit linear DNG. The Windows app and command line both work offline from the same `RAW0001.BIN`. Choose grayscale, experimental color or both.

[**Download V0.1 Build 0001 for Windows x64**](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1-b0001/RAWSpark-V0.1-b0001.zip) · [Release and checksums](https://github.com/FamousMaslina/RAWSpark/releases/tag/V0.1-b0001) · [Run from source](DEVELOPMENT.md)

## One exposure, two DNGs

| Grayscale | Experimental color |
| :---: | :---: |
| ![Grayscale DNG preview of a laptop on textured fabric](examples/RAW0001-grayscale.png) | ![Color DNG preview with warm fabric and red and green laptop stickers](examples/RAW0001-color.png) |
| [Download grayscale DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1-b0001/RAW0001-grayscale.dng) | [Download color DNG](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.1-b0001/RAW0001-color.dng) |

These are the previews embedded in the two [example files](examples/). Both came from the [first EXSpark camera capture](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.2-build1-core-v0.8/evidence/camera.json), taken at **1/2 s and f/2.8**. Open either DNG in a raw editor to explore the full image without needing the camera.

Look at the stickers near the lower right of the keyboard. In grayscale, their brightness comes from all four sensor filters. In color, RS uses differences between the cyan, magenta, yellow and green measurements to recover the red and green patches. The camera JPEG plays no part in either conversion.

## Windows x64

Extract the entire `RAWSpark-V0.1-b0001.zip` archive. Keep `_internal` beside both executables. No Python installation is needed.

1. Copy the completed **RAW0001.BIN** to a new folder on the PC. Keep the original and its camera JPEG.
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

Omit `--output` to save beside the input. Existing files are never replaced. Repeated camera filenames need separate output folders or a renamed local BIN. The CLI prints the paths on success and returns a nonzero exit code on error. Both interfaces validate length, the EXR1 header, the layout, Core body CRC and both capture checksums. Blank EXB1 slots, partial files, JPEGs and individual fields are unsupported.

## Image handling

RS reads 1,616 samples per row, ten bits each, and skips 28 trailing bytes. It interleaves 602 A rows and 601 B rows starting with A. It stores all 1,616 × 1,203 reconstructed pixels and suggests a 1,600 × 1,200 crop at (8, 3). The field order and crop are estimates based on RAW-01. Readers that ignore the crop may show the full image.

RS interpolates yellow/cyan and green/magenta planes. Grayscale averages all four. Color adapts Olympus statistics coefficients, normalizes against the Diag4 white sample, applies limited automatic white balance and restores luminance detail after smoothing chroma. It stores approximate linear sRGB with a D65 matrix and one stop of highlight headroom. Values beyond the encoding range are clipped. The 16-bit container preserves interpolation precision from a ten-bit input.

The DNG includes a 320 × 240 preview, a raw image digest and shutter and aperture when available. The capture header supplies neither ISO nor capture time. RS leaves those fields unset. See [Adobe's explanation of linear DNG](https://helpx.adobe.com/camera-raw/desktop/dng-and-file-formats/adobe-dng-converter.html) and the [DNG specification](https://www.adobe.com/support/downloads/dng/dng_sdk.html).

## Validation

The original RAW-01 BIN matched SHA-256 `73abdf6f2dbf6489549ea215010e3bb847ee8864135e2b2a1502b90f98a0909d`. All 1,944,048 unpacked samples matched the independent EXSpark extraction. The packaged CLI and GUI conversion controls produced identical DNGs. Adobe DNG Converter 19.0 generated previews and losslessly recompressed both examples. LibRaw decoded the originals and the Adobe copies to identical raw arrays. Lightroom import and other editors remain untested.

The reference capture used the following expected EXSpark pair. The installed firmware was not read back.

| Component | SHA-256 |
| --- | --- |
| Firmware V2.2 Build 1 | `c91a58cca18035b014dafd5fc1286c7283e453cfdf1e1c9ae9b00a7b09298326` |
| Core V0.8 | `73642f708ccc02b1ff1634e620cb29110a533843bea1262259c14c3e98ae0cd1` |

Only Core V0.8 EXR1 captures with body CRC `6DDA2F53` are supported by this build.
