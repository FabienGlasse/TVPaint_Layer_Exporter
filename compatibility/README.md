# TVPaint 12 compatibility kit

This kit checks TVPaint Layer Exporter 1.0.2 on TVPaint 12.1.0 against exports recorded on TVPaint 11.7.3. It includes the saved sample scene, reference PNGs, a local test runner and visual expectations.

## Run on the test computer

1. Install the 1.0.2 exporter with either installer, or use Check for updates from an existing installation.
2. Extract this entire kit into a writable local folder. Keep its structure intact.
3. Save your work and leave only the intended TVPaint 12.1.0 instance open.
4. Open **scene/Forest_Shot_010.tvpp**. Keep the supplied file unchanged.
5. Open **Run Compatibility.bat**. It uses the exporter's installed Python and writes into a new **Results/Run_…** folder.

If the exporter lives outside its default installation folder, drag that installation folder onto the BAT file or pass its path as the first argument.

The report records the tested build, Python and dependency versions, bridge information when available, the connected TVPaint version, exported names, pixel differences, timings, cancellation/resume results and scene restoration. A failed setup or connection produces a blocked check and an error log.

All evidence stays local. Review the report's machine paths and screenshots before sharing it.

## Instructions for Codex on the test computer

Read **EXPECTED.md**. Start with the installed release and keep its source intact while testing. Run the automated checks, then inspect the actual exporter window and record the UI observations. UI checks remain MANUAL until observed.

For the TVPaint 12 folder test, run the command below using the installed exporter's Python. This creates an empty hidden folder in the disposable sample and saves **Folder_review.tvpp** inside that run's Results directory.

~~~powershell
& "$env:LOCALAPPDATA/TVPaintLayerExporter/venv/Scripts/python.exe" -I ./check_configuration.py --app "$env:LOCALAPPDATA/TVPaintLayerExporter" --expected-version 12.1.0 --folders
~~~

Open the resulting folder review project and refresh the exporter before checking its divider. Use a fresh copy of the supplied sample for each new automated run.

To record an observation and copy its screenshot into the evidence directory, use the existing check ID from compatibility-report.json.

~~~powershell
& "$env:LOCALAPPDATA/TVPaintLayerExporter/venv/Scripts/python.exe" -I ./check_configuration.py --report "./Results/Run_REPLACE" --note ui-folders --status FAIL --actual "Describe the observed disparity and whether it survives reopening." --evidence "./folder-state.png"
~~~

Valid observation states are PASS, FAIL, BLOCKED and REVIEW. Each edit retains the prior observation in the report history.

## Return the results

Return the complete run folder, including **Compatibility Report.md**, **compatibility-report.json**, actual exports, difference images and UI screenshots. Include the saved folder review project if its behaviour differs. Record the exact TVPaint version, installer method and whether a fresh launch or reopened scene reproduces each discrepancy.
