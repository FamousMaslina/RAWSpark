# RAWSpark

**V0.3 Build 0015 introduces the Olympus CAMEDIA C-720 Ultra Zoom.** Open a C-720UZ `.RAW` or a C-2 / D-230 `.BIN` in the same Windows app or command line. RAWSpark preserves the original 10-bit samples in a native Bayer DNG for the C-720UZ.

[**Download V0.3 for Windows x64**](https://github.com/FamousMaslina/RAWSpark/releases/tag/V0.3-b0015) · [Stable V0.2.5 for C-2](https://github.com/FamousMaslina/RAWSpark/releases/tag/V0.2.5-b0011) · [Build and test](DEVELOPMENT.md)

| Camera | Input | Default output |
| --- | --- | --- |
| [C-720 Ultra Zoom](#olympus-c-720-ultra-zoom) | EXSpark C-720UZ Firmware V0.1 · `.RAW` | One native Bayer DNG |
| [C-2 / D-230](#olympus-c-2--d-230) | [Supported Core versions](#capture-support) · EXR1 `.BIN` | Natural Color and Grayscale DNGs |

## Olympus C-720 Ultra Zoom

1. Use [EXSpark C-720UZ Firmware V0.1 and its leaf trigger](https://github.com/FamousMaslina/EXSpark/releases/tag/c720uz-fw-v0.1) to take a RAW photo. Copy the completed file from SmartMedia to your computer.
2. Extract the Windows ZIP. Keep `_internal` beside `RAWSpark.exe` and `rs.exe`. Select the `.RAW` in RAWSpark. The mode switches to **C-720UZ · Native Bayer DNG** automatically.
3. Choose an output folder and click **Convert**. A file such as `P1010024.RAW` becomes `P1010024.dng`. Enable **Embed the original RAW or BIN** for exact recovery with **Extract original**. Always keep a separate copy of the input.

The DNG stores the full 2,016 × 1,500 sensor mosaic with a suggested 1,984 × 1,488 crop. Colour, white balance, RGGB order, black level and crop are provisional. Adjust white balance in your editor. The original sensor plane is independent of the preview and rendering estimates. A Denoise run succeeded on an early DNG from this camera. Editor support varies.

A headerless file cannot identify its camera or verify a checksum. Only use the C-720UZ V0.1 format. RAWSpark checks the exact length, ten-bit alignment and capture probes. A valid layout cannot rule out every damaged file. Embedded originals include all source bytes, so leave embedding off when sharing files if you want to keep those bytes private.

## Olympus C-2 / D-230

V0.3 keeps all ten supported EXR1 producer IDs, including [Firmware V3.2-RC2 with Core V1.2-RC2-B3](https://github.com/FamousMaslina/EXSpark/releases/tag/fw-v3.2-rc2-core-v1.2-rc2-b3). The default pair and opt-in Native CMYG warning still apply.

Keep the matching Olympus JPEG for focus information. EXSpark records the lens target in the JPEG MakerNote. RAWSpark reads the sensor data from the BIN. The RC2-B3 producer was tested with two emulated captures. Physical RC2-B3 RAW validation is pending. The White Paper JPEG comparison shows the camera’s processing. RAWSpark does not apply the camera’s custom WB gains to the DNG.

> [!WARNING]
> Back up the BIN files and matching JPEGs before flushing or reusing slots. Check each file before clearing its slot.
>
> **Avoid opening Native CMYG in darktable 5.6.2.** Its command-line exporter crashed on a native test file. Choose a linear mode for darktable or RawTherapee. Native CMYG is experimental and off by default.

## Working with Core V1.2-RC2-B3, V1.2-RC1 and V1.1

The camera saves the original samples in both standard and Histogram modes. A sequence may skip an interrupted slot. For example, the first usable capture may be RAW0002.BIN. Convert completed EXR1 files individually.

For files from early test builds, RAWSpark preserves the samples stored in each file. If you have original and edited versions, retain both. The EXR1 header has no film flag.

## Choose a C-2 output

Extract the complete ZIP and keep `_internal` beside `RAWSpark.exe` and `rs.exe`. Start RAWSpark, select a completed RAW0001.BIN through RAW0004.BIN on your computer, choose a new output folder and click **Convert**.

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

C-720UZ files select native Bayer automatically. Mode selection and extra Bayer copies apply only to C-2 files.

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

| EXSpark Core | Body CRC | Validation |
|---|---|---|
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

For the C-2, RAWSpark checks the file size, EXR1 header, field layout, Core identifier and both checksums. Blank EXB1 slots, flushed EXF1 slots and incomplete captures are rejected. The DNG carries shutter time and aperture when present, including f/9.0 for aperture code 90. EXR1 omits ISO and capture time. Keep the matching JPEG for those details.

## Editor compatibility

The V0.2 experimental build opened all four outputs from one photo in Lightroom Classic 12.3 Library at 1600 × 1200. Develop, export and AI Denoise remain unverified there. Adobe DNG Converter 19.0 preserved the raw values of all four release examples. RawTherapee 5.13 exported native files with a green cast and a different crop. RawTherapee and darktable both exported Olympus Color successfully in the experimental tests.

Natural Color and Grayscale retain the V0.1.2 processing. The experimental profile uses a fixed white estimate and can look too warm. The field order and suggested crop remain provisional. See [processing and tests](DEVELOPMENT.md) and [earlier examples](https://github.com/FamousMaslina/RAWSpark/tree/V0.2-b0006/examples).

## Research credit for V0.2+

Special thanks to the [Nikon Coolpix E2500 research site](https://e2500.narod.ru/index_e.htm). Its [two-field RAW documentation](https://e2500.narod.ru/raw_format_e.htm) and the [raw2nef](https://e2500.narod.ru/raw2nef_e.htm) and [raw2dng](https://e2500.narod.ru/raw2dng_e.htm) sources helped RAWSpark describe the four-color mosaic in DNG and compare legacy color matrices with Olympus JPEGs. The C-2 profile uses measurements from the Olympus C-2.
