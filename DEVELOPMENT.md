# Building and checking RAWSpark

The source version runs with Python 3.10+ and NumPy. The GUI also needs Tk. Run from this directory.

```powershell
python -m pip install numpy
python gui.pyw
python rs.py --help
```

For the Windows build use 64-bit Python 3.13 with Tk, NumPy 2.5.5 and PyInstaller 6.22.3. Use a fresh output directory for each build. The release executables share a runtime folder. Keep the README and runtime license notices with the distributed files.

```powershell
python -m pip install numpy==2.5.5 pyinstaller==6.22.3
python -m PyInstaller --distpath dist RAWSpark.spec
```

Run the regression tests from this repository root. They generate packed EXR1 frames, verify aperture codes 28, 56, 90 and 91 with Core V0.11, check all four slot names, reject flushed slots, check output handling and decode the two published examples with LibRaw through rawpy. Test-only dependencies are rawpy and tifffile.

```powershell
python -m pip install rawpy tifffile
python -B test_rs.py -v
```

For an additional camera regression test, set `RS_RAW01` to a directory containing the original RAW-01 `RAW0001.BIN` and the EXSpark extractor's `decoded/A.pgm` and `decoded/B.pgm`. The original camera files are outside this repository. Only the reference comparison is skipped when this directory is unavailable.

## Evidence

- [EXR1 layout and extraction](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.4-core-v0.11/RAW.md)
- [CMYG reconstruction and reference coefficients](capture.py)
- [RAW-01 camera report](https://github.com/FamousMaslina/EXSpark/blob/main/versions/fw-v2.2-build1-core-v0.8/evidence/camera.json)
- [Example outputs from the Windows CLI](examples/)

The color checks use synthetic repeated cells from three rounded Diag5 sample means. They establish the dominant primary for those inputs. The extracted Windows CLI also converted the original V0.8 reference and all four V0.10 camera slots to both linear modes. The V0.11 checks used one synthetic EXR1 written by the emulated Core and three header variants with recomputed checksums. LibRaw decoded all 18 DNGs. No chart calibration was performed.
