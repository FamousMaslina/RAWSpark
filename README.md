# RAWSpark

**V0.6.1 Build 0021 · Konica Minolta DiMAGE Z2, Olympus CAMEDIA C-2 / D-230 and C-720 Ultra Zoom**

Convert several EXSpark captures together. RAWSpark now transfers C-720UZ exposure settings to standard DNG EXIF fields and corrects pink skies in affected ISO 64 captures.

[Windows releases](https://github.com/FamousMaslina/RAWSpark/releases) · [Build and test](DEVELOPMENT.md)

| Camera | Input | Default output |
| --- | --- | --- |
| [DiMAGE Z2](#konica-minolta-dimage-z2) | EXS-Z2 5,869,568-byte `.RAW` | One native Bayer DNG with available EXIF |
| [C-720 Ultra Zoom](#olympus-c-720-ultra-zoom) | EXSpark 2,016 × 1,500 `.RAW` | One native Bayer DNG with available EXIF |
| [C-2 / D-230](#olympus-c-2--d-230) | Completed EXR1 `.BIN` | Natural Color and Grayscale DNGs |

## Convert several photographs

1. Copy your files to a PC. Extract the Windows ZIP and keep `_internal` beside `RAWSpark.exe` and `rs.exe`.
2. Click **Add files**. Use Ctrl or Shift to select several `.BIN` and `.RAW` files together. Add more folders by repeating the selection. Remove unwanted rows or clear the queue.
3. Choose a C-2 output mode if needed. Z2 and C-720UZ files always use native Bayer. Enable **Embed the original** for lossless extraction later.
4. Choose a destination or leave it blank to save beside each input. Click **Convert all**. The app processes one file at a time. Select a row for the full result.

A bad or blank slot does not stop the rest of the batch. Existing files are never replaced. If two folders contain the same slot name, leave the destination blank or use different output folders. Closing during conversion finishes the current file before exiting.

## Konica Minolta DiMAGE Z2

**✅ Lightroom AI Denoise** worked on an ISO 800 DiMAGE Z2 capture converted to a native Bayer DNG with RAWSpark V0.5. As with the C-720UZ, open the resulting `.dng` in Lightroom and select **Denoise**. No extra Bayer copy is needed.

In EXS-Z2 V1.0 B3, enable **FEATURES → RAW EXIF** before shooting. Convert the `.RAW` directly. No matching JPEG is required. The DNG has standard ISO, exposure time, f-number, exposure program and exposure mode fields. These work independently of **Embed the original**. The RAW does not supply a capture date, focal length or measured white balance. RAWSpark leaves missing exposure tags unset on older captures and when RAW EXIF is off.

The file retains all 2,288 × 1,710 sensor samples with a suggested 2,272 × 1,704 crop. White balance and color are provisional. A damaged metadata block can prevent conversion. Keep the original file. The EXIF checksum only covers the metadata.

~~~powershell
.\rs.exe PICT0001.RAW PICT0002.RAW -o Converted
~~~

## Olympus C-720 Ultra Zoom

A completed `.RAW` file such as `P1010024.RAW` becomes `P1010024.dng`. Use **Extract original** to recover an embedded file. Keep a separate backup.

**✅ Lightroom AI Denoise** worked on a native Bayer DNG converted from a C-720UZ capture. Convert the `.RAW` in RAWSpark, then open the resulting `.dng` in Lightroom and select **Denoise**. No extra Bayer copy is needed.

The DNG stores the full 2,016 × 1,500 sensor mosaic with a suggested 1,984 × 1,488 crop. Colour, white balance, RGGB order, black level and crop are provisional. Adjust white balance in your editor. The original sensor plane is independent of the preview and rendering estimates.

**RAW EXIF.** When EXSpark records exposure data, RAWSpark reads the shutter speed, aperture, ISO and exposure mode from the RAW itself. Two C-720UZ captures at ISO 1250, 1/4 s and f/2.8 in Program AE retained those settings and all 3,024,000 samples in DNG. The matching JPEG is optional. Older files without the exposure packet stay untagged. The packet checksum covers only the metadata.

**Pink sky correction.** Some earlier ISO 64 captures clip at different levels on alternating sensor rows. RAWSpark recognises the pattern and adjusts the DNG white level and exposure baseline. Reconvert the original RAW to apply the correction. It preserves the sensor samples and cannot recover clipped detail. The detector is experimental. A recorded ISO other than 64 keeps the standard white level.

Only use the EXSpark C-720UZ layout. RAWSpark checks the exact length, ten-bit alignment and capture probes. A valid layout cannot rule out every damaged file. Embedded originals include all source bytes, so leave embedding off when sharing files if you want to keep those bytes private.

## Olympus C-2 / D-230

Core V1.3 and older EXR1 captures use the same decoder. The producer ID is metadata. RAWSpark checks the actual layout and both checksums before decoding. It does not apply the camera’s custom WB or FILM settings to a DNG. Keep the matching JPEG for the in-camera look and metadata.

> [!WARNING]
> Back up the BIN files and matching JPEGs before flushing or reusing slots. Check each file before clearing its slot.
>
> **Avoid opening Native CMYG in darktable 5.6.2.** Its command-line exporter crashed on a native test file. Choose a linear mode for darktable or RawTherapee. Native CMYG is experimental and off by default.

## Working with RAW slots

The camera saves the original samples in both standard and Histogram modes. A sequence may skip an interrupted slot. For example, the first usable capture may be RAW0002.BIN. Select completed EXR1 slots together.

For files from early test builds, RAWSpark preserves the samples stored in each file. If you have original and edited versions, retain both. The EXR1 header has no film flag.

## Choose a C-2 output

| Windows app | CLI mode | Result |
|---|---|---|
| Both (default) | `both` | Grayscale and Natural Color |
| Natural Color | `color` | Linear RGB with limited automatic white balance, saved as `-color.dng` |
| Olympus Color | `calibrated` | Linear RGB with an experimental JPEG-derived C-2 profile, saved as `-calibrated.dng` |
| Grayscale | `grayscale` | A single linear channel combining all four filters |
| Native CMYG | `cmyg` | The measured ten-bit mosaic in 16-bit words, saved as `-cmyg.dng` |
| All four DNGs | `all` | The three linear outputs and the experimental native mosaic |

**Embed the complete original BIN** stores the header, row tails and sensor data losslessly in each file. Use **Extract original** on the original RAWSpark DNG to recover a verified copy. Keep the original BIN separately, since other applications can drop the embedded file on re-export. Leave embedding off when sharing a DNG if you want to keep the BIN private.

**Bayer copies** sample a reconstructed linear image on an RGGB grid. The C-2 uses CMYG. The copies are experimental, including for AI Denoise, and are unavailable in native-only mode.

## One exposure, three color renderings

An Olympus C-2 photographed a FinePix, Fujifilm instax mini film and a PowerShot A620 at ISO 400, 1/25 s and f/2.8 with flash off. The first image is the camera JPEG. The other three are full-size previews generated by Adobe DNG Converter 19.0 from the same Core V0.10 capture, `RAW0003.BIN`.

| Olympus JPEG | Natural Color |
| :---: | :---: |
| <img src="examples/P1010012.JPG" alt="Olympus JPEG of two cameras and an instax mini box" width="360"> | <img src="examples/RAW0003-color-adobe.jpg" alt="Natural Color with automatic white balance" width="360"> |
| **Olympus Color** | **Native CMYG in Adobe DNG Converter** |
| <img src="examples/RAW0003-calibrated-adobe.jpg" alt="Linear RGB using the new C-2 profile" width="360"> | <img src="examples/RAW0003-cmyg-adobe.jpg" alt="Adobe rendering of the four-color sensor mosaic" width="360"> |

Look at the white film box and silver camera bodies. Natural Color reduces the warm cast. Olympus Color keeps more of the camera JPEG's warmth. With Native CMYG the editor reconstructs color from the sensor mosaic, so results vary by reader.

Try the linear DNGs at full resolution. [Natural Color](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.2-b0006/RAW0003-color.dng) · [Olympus Color](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.2-b0006/RAW0003-calibrated.dng) · [Grayscale](https://github.com/FamousMaslina/RAWSpark/releases/download/V0.2-b0006/RAW0003-grayscale.dng)

## Command line

Pass multiple input paths to `rs.exe`. Mixed batches apply mode and Bayer-copy options to C-2 inputs only. For a C-720UZ-only batch, omit those options. A failed input is listed on stderr and the command returns a nonzero exit code after trying the remaining files.

```powershell
.\rs.exe RAW0001.BIN RAW0002.BIN P1010024.RAW -o Converted --embed-original
.\rs.exe Converted\RAW0001-color.dng Converted\P1010024.dng --extract-original -o Recovered
```

C-720UZ examples

```powershell
.\rs.exe P1010024.RAW --embed-original -o Native
.\rs.exe Native\P1010024.dng --extract-original -o Recovered
```

C-2 examples

```powershell
.\rs.exe RAW0003.BIN --mode both --output Linear
.\rs.exe RAW0003.BIN -m cmyg --embed-original -o Native
.\rs.exe RAW0003.BIN -m calibrated -o Olympus
.\rs.exe RAW0003.BIN -m all --bayer-copy -o Compare
.\rs.exe Native\RAW0003-cmyg.dng --extract-original -o Recovered
.\rs.exe --version
```

Omit `--output` to save beside the source. Existing files are never replaced. Repeated slot names need separate folders or renamed local copies. Neither front end needs the camera JPEG to convert.

## Capture support

The following C-2 producer IDs are examples from the regression set. Other IDs are accepted with the same validated EXR1 layout.

| EXSpark Core | Body CRC | Validation |
|---|---|---|
| **V1.3** | `891C8100` | Two emulated V3.2 captures |
| **V1.2-RC2-B3** | `C06DF66E` | Two emulated saves with Firmware V3.2-RC2 |
| **V1.2-RC1** | `26CBEA16` | Standard and Histogram saves from the emulated RC1 Core |
| V1.1 (Build 3) | `56989334` | Standard and Histogram captures tested in emulation |
| V1.1 Build 2 (test) | `1824A57D` | Standard EXR1 saved after skipping an interrupted slot in emulation |
| V1.1 (first test) | `416C70A4` | Standard and paired original and film-edited EXR1 files from the emulated Core |
| V1.0.1 | `DDFE7DA8` | One archived camera file and one synthetic capture from the emulated Core |
| V1.0 | `3D4569EF` | Two captures from a physical C-2, 1/25 s and 1/60 s at f/2.8 |
| V0.11 | `656C5BC7` | Four synthetic files, including one written by the emulated Core |
| V0.10 | `A2369616` | Four C-2 captures |
| V0.8 | `6DDA2F53` | One C-2 capture |

For the C-2, RAWSpark checks the file size, EXR1 header, field layout, reserved words and both checksums. Blank EXB1 slots, flushed EXF1 slots and incomplete captures are rejected. The DNG carries shutter time and aperture when present, including f/9.0 for aperture code 90. EXR1 omits ISO and capture time. Keep the matching JPEG for those details.

## Editor compatibility

**C-2 / D-230.** Lightroom Classic 12.3 Library opened all four outputs from one C-2 photo converted with the V0.2 experimental build at 1600 × 1200. Develop, export and AI Denoise remain unverified for those C-2 files. Adobe DNG Converter 19.0 preserved the raw values of all four release examples. RawTherapee 5.13 exported native files with a green cast and a different crop. RawTherapee and darktable both exported Olympus Color successfully in the experimental tests.

Natural Color and Grayscale retain the V0.1.2 processing. The experimental profile uses a fixed white estimate and can look too warm. The field order and suggested crop remain provisional. See [processing and tests](DEVELOPMENT.md) and [earlier examples](https://github.com/FamousMaslina/RAWSpark/tree/V0.2-b0006/examples).

## Research credit for V0.2+

Special thanks to the [Nikon Coolpix E2500 research site](https://e2500.narod.ru/index_e.htm). Its [two-field RAW documentation](https://e2500.narod.ru/raw_format_e.htm) and the [raw2nef](https://e2500.narod.ru/raw2nef_e.htm) and [raw2dng](https://e2500.narod.ru/raw2dng_e.htm) sources helped RAWSpark describe the four-color mosaic in DNG and compare legacy color matrices with Olympus JPEGs. The C-2 profile uses measurements from the Olympus C-2.
