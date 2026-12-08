# Expected results

## Automated checks

- Build files match exporter 1.0.2. The connected host is TVPaint 12.1.0. Resolve build or host-version differences before interpreting image differences.
- The reference clip is Animation at 1280 × 720, 24 fps, frames 1–48. From top to bottom its image layers are Rim light, Cleanup, Colour flats, Shadows, Background and Rough animation.
- Colour groups are D/yellow, A/red for both Cleanup and Colour flats, B/blue, C/green and Default/grey. Rough animation is hidden.
- Auto exports five visible image layers independently. Layer Colors exports four groups. Combined exports Cleanup and Colour flats together as Character.
- Custom flat output uses Highlights, Character, Shadows and Environment with SH010 prefixes, numbering from 1001 and four digits. The range/prefix case starts at frame 2 and adds COMP folder prefixes.
- PNG comparison uses decoded RGBA pixels. RGB beneath zero alpha is ignored. A one-level RGB-only difference is REVIEW. Alpha differences, dimension differences and larger changes are FAIL. The runner retains actual images and writes a difference image for changed pixels.
- Exports restore visibility, current layer and frame, background, save mode and alpha settings.
- PNG cancellation/resume preserves existing frames. TIFF resume has a known reference failure caused by TVPaint's save timestamp. Record its actual result on 12.1.0. A reproduction stays FAIL in the report with a known-reference-issue marker.

The reference is a small smoke test. Its artwork appears on the first frame followed by blank frames. It exercises numbering and frame changes, but timing from this scene does not establish large-production-scene performance.

## Real window checks

1. Check AUTO, LAYER COLORS and MANUAL in order. Each activates the correct workflow and orange button.
2. In Layer Colors, check group selection and partial selection of individual layers. Check top-layer, bottom-layer, group-name and universal-colour naming. Preview names follow the checked layers.
3. Inspect Use custom names with several groups. Swatches remain visible, filenames are grey, rows are compact and scrolling disappears when the rows fit. Enter duplicate and invalid names. Export must remain blocked until corrected.
4. In Manual Mode, export Character, then another name into the same folder. Attempt Character again. Check the conflict warning, explicit overwrite action and preservation of the other sequence. Keep these visual-test exports separate from automated results.
5. On the folder review project, refresh the exporter. QA folder should show as hidden and unselectable. Confirm All and Visible never select it for rendering.
6. Resize to the minimum window size. Footer actions remain accessible. Close and reopen the exporter. It starts in Auto Mode.
7. For every discrepancy, capture the exact state, refresh, reopen the scene and try a fresh exporter launch. Record which attempts reproduce it.

Hidden means absent, disabled means present but unselectable, and collapsed means its settings are folded away. Report those states separately.

## Deployment checks

Record whether this computer used the CMD installer, conventional installer or in-app update, and whether the installation was fresh or upgraded. Check that the launcher, User Guide and uninstaller point to the intended installation. Keep setup.log with the evidence if installation fails.

Test an upgrade with existing preferences and a separate export folder. Confirm their preservation. Record any administrator prompt and the component that required it. Perform removal tests only with the user's approval and record the chosen shared-component options.

Automated pixel tests do not establish visual UI behaviour or clean-machine installation. Leave those checks untested until observed on the target computer.
