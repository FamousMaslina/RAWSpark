# Building and checking RAWSpark V0.6.1

Python 3.10+ and NumPy run the CLI. The desktop app also needs Tk. Run from the repository root.

```powershell
python -m pip install numpy
python gui.pyw
python rs.py --help
```

## Windows x64

Build 0021 uses Python 3.13.17 with Tk, NumPy 2.5.5 and PyInstaller 6.22.3. Use a fresh output directory and keep the shared runtime and applicable license notices with the executables.

```powershell
python -m pip install numpy==2.5.5 pyinstaller==6.22.3
python -m PyInstaller --distpath dist RAWSpark.spec
```

## DiMAGE Z2

The [Z2 decoder](z2.py) reverses each four-byte group in the two 2,934,784-byte fields, unpacks pairs of 12-bit samples and interleaves the 855 rows of each field. Each field ends with 424 non-image bytes. RAWSpark checks both tails for characteristic fill. A 216-byte B3 packet in the second tail starts 424 bytes before EOF. The reader checks the signature, CRC32, model, directory structure, fixed EXIF field offsets and exposure bounds. It writes the six supported fields to the Exif IFD referenced by tag 34665 in IFD0. Untagged captures have no Exif IFD. The optional original preserves both tails.

The BGGR plane uses 16-bit words with values from 0 to 4095. Crop origin is (10, 4). The matrix and approximate daylight gains follow LibRaw's Z2 profile. Only the preview is rendered. The camera checks include four B2 RAWs without metadata and four B3 Manual exposures at 1/50 s, f/2.8 and ISO 400, 500, 640 and 800. Source tests use a generated ramp and malformed packet cases.

## C-720UZ · 10-bit Bayer RAW

Build 0021 uses white 755 and baseline 0 EV only when the measured alternating-row saturation pattern is present. See _white_level in c720uz.py. Two ISO 64 daylight frames informed the thresholds. A recorded ISO other than 64 bypasses detection. Untagged files still use the measured pattern. Other scenes remain unverified. The default profile follows below.

The [reader and native DNG writer](c720uz.py) accept only 6,048,000 bytes. Each sample occupies bits 15 through 6 of a little-endian 16-bit word. The six low bits must be zero except for the optional C7X7 packet in bits 0 through 3 of words 32 through 95. Two consecutive nibbles, least significant first, encode one byte. The 32 bytes contain C7X7, two unsigned exposure time fields, two unsigned aperture fields, ISO, native program and CRC32 of the preceding 28 bytes. Integers are little-endian uint32. Native programs 0 to 3 map to P, A, S and M. The remaining programs use Olympus program 5. Every row is checked for capture probes at byte offsets 0, 2016 and 4028. A single-valued file is rejected. No EXR1 header or timestamp is present.

The DNG preserves every sample. The suggested crop starts at (16, 6), with provisional RGGB phase, black 16 and white 1023. A D65 matrix and a midtone estimate supply initial colour. The RGB thumbnail is derived from the crop. No rendering adjustments are applied to the stored mosaic. Optional lossless embedding preserves the complete RAW. On recovery RAWSpark validates the embedded file and chooses the output extension from the verified layout.

The five camera captures contain 15,120,000 samples in total. The validation procedure compares each TIFF and LibRaw plane to the original words shifted right six bits, then compares restored originals byte for byte. The public tests use a synthetic ten-bit ramp, a dark frame, and invalid lengths, probes and bit patterns.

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

The EXR1 decoder validates the header CRC including word 15, but the value of word 15 never gates decoding. The camera-specific geometry, slot ID, reserved words, payload length and payload CRC must still match. A new sensor layout would need its own decoder. A version number alone cannot grant compatibility.

The suite covers unlisted and zero producer IDs, an unknown producer with a damaged payload, all four Core V0.11 slots, aperture code 90, invalid and flushed files, no-overwrite behavior, output cleanup, native samples, channel order, color targets, Bayer copies and embedded recovery. Mixed CLI batches exercise both formats and continue past errors. The Tk queue uses a single worker, with UI updates on the main thread.

The Windows regression set includes eight archived C-2 captures and seventeen emulated or synthetic inputs, including two saves with Core V1.3. The C-720UZ set includes three V0.1 and two V0.2 camera captures. The reference checks compare the full sensor plane, rendered DNGs and extracted originals. Capture support does not imply a calibrated color match.

## Research credit for V0.2+

Special thanks to the [Nikon Coolpix E2500 research site](https://e2500.narod.ru/index_e.htm). Its [two-field RAW documentation](https://e2500.narod.ru/raw_format_e.htm) and the [raw2nef](https://e2500.narod.ru/raw2nef_e.htm) and [raw2dng](https://e2500.narod.ru/raw2dng_e.htm) sources helped RAWSpark describe the four-color mosaic in DNG and compare legacy color matrices with Olympus JPEGs. The C-2 profile uses measurements from the Olympus C-2.
