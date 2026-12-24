# Building and checking RAWSpark V0.3

Python 3.10+ and NumPy run the CLI. The desktop app also needs Tk. Run from the repository root.

```powershell
python -m pip install numpy
python gui.pyw
python rs.py --help
```

## Windows x64

Build 0015 uses Python 3.13.17 with Tk, NumPy 2.5.5 and PyInstaller 6.22.3. Use a fresh output directory and keep the shared runtime and applicable license notices with the executables.

```powershell
python -m pip install numpy==2.5.5 pyinstaller==6.22.3
python -m PyInstaller --distpath dist RAWSpark.spec
```

## C-720UZ · Firmware V0.1

The [reader and native DNG writer](c720uz.py) accept only 6,048,000 bytes. Each sample occupies bits 15 through 6 of a little-endian 16-bit word. The six low bits must be zero. Every row is checked for V0.1 probes at byte offsets 0, 2016 and 4028. A single-valued file is rejected. There is no EXR1 header, ISO, exposure time or timestamp.

The DNG preserves every sample. The suggested crop starts at (16, 6), with provisional RGGB phase, black 16 and white 1023. A D65 matrix and a midtone estimate supply initial colour. The RGB thumbnail is derived from the crop. No rendering adjustments are applied to the stored mosaic. Optional lossless embedding preserves the complete RAW. On recovery RAWSpark validates the embedded file and chooses the output extension from the verified layout.

The three camera captures contain 9,072,000 samples in total. The validation procedure compares each TIFF and LibRaw plane to the original words shifted right six bits, then compares restored originals byte for byte. The public tests use a synthetic ten-bit ramp, a dark frame, and invalid lengths, probes and bit patterns.

## C-2 DNG modes

The [EXR1 reader](capture.py) unpacks 1,616 ten-bit MSB-first samples and skips 28 trailing bytes in each 2,048-byte row. It interleaves field A (602 rows) with B (601 rows), starting with A. The 1,616 × 1,203 raster has a suggested 1,600 × 1,200 crop at (8, 3). The physical first row and exact crop are provisional. See the [EXSpark RAW format](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.4-core-v0.11/RAW.md).

* Natural Color uses the original Olympus statistics coefficients, reference white, limited automatic white balance and smoothed chroma. Grayscale averages the interpolated four planes.
* The [C-2 profile](cmyg.py) fits a four-by-three XYZ-to-camera matrix to patches from five paired RAW and JPEG frames in three scene groups. It uses a fixed white estimate. D65 is the working reference. No measured illuminant or color chart was available. The rendering can shift under other lighting.
* [Native CMYG](dng.py) stores a single CFA channel in unsigned 16-bit words, retaining values 0–1023. The full mosaic starts yellow/cyan above green/magenta. The plane order is green, magenta, cyan, yellow for both the matrix and neutral. The DNG preview and Olympus Color share the C-2 profile. Display processing never changes the native strip.
* RGGB copies sample the linear crop after reconstruction. Original [BIN embedding and recovery](original.py) use compressed blocks, a digest and EXR1 validation. Only embedding preserves the complete source file.

## Regression tests

```powershell
python -m pip install rawpy tifffile
python -B test_rs.py -v
```

For the camera reference test set `RS_RAW01` to the directory holding the [first camera capture](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.2-build1-core-v0.8/evidence/camera.json) as `RAW0001.BIN` and the EXSpark extractor's `decoded/A.pgm` and `decoded/B.pgm`. These inputs are external. Only that test is skipped when the variable is unset.

All 27 tests passed with the reference present. They cover EXR1 checks, all four Core V0.11 slots, aperture values including 90, invalid and flushed files, no-overwrite behavior, output cleanup, native samples, channel order, color targets, Bayer copies and BIN recovery.

Core V1.2-RC2-B3 uses producer ID `C06DF66E`. Build 0014 adds this ID without changing the decoding or rendering algorithms. RC1 support (`26CBEA16`) remains available. Core V1.1-Build3 uses producer ID `56989334` for standard and Histogram saves. Core V1.1-Build2 uses producer ID `1824A57D`. Core V1.1 identifies its completed slots with body CRC `416C70A4` in header word 15. The reader retains the previous layout, file length, header and payload CRC checks and accepts only known producer IDs. Earlier Cores applied the optional Film recipe before serialization. Build3 saves the original samples only. The two slot tests use different sample values across the 1,024-byte writer boundary in both fields and verify exact embedded BIN recovery.

The Windows package validation covers eight archived camera captures and fifteen emulated or synthetic inputs. These include two RC2-B3 saves and two Core V1.2-RC1 saves, one with Histogram enabled. Each input is checked against an independent unpacker for all 1,944,048 native samples. Seven output modes per input give 161 LibRaw decode and embedded BIN recovery checks. The regression set compares 84 raw arrays and previews with Build 0008. Hardware validation of an RC2-B3 EXR1 is pending.

## Research credit for V0.2+

Special thanks to the [Nikon Coolpix E2500 research site](https://e2500.narod.ru/index_e.htm). Its [two-field RAW documentation](https://e2500.narod.ru/raw_format_e.htm) and the [raw2nef](https://e2500.narod.ru/raw2nef_e.htm) and [raw2dng](https://e2500.narod.ru/raw2dng_e.htm) sources helped RAWSpark describe the four-color mosaic in DNG and compare legacy color matrices with Olympus JPEGs. The C-2 profile uses measurements from the Olympus C-2.
