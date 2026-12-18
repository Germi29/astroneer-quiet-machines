# Changelog

## 1.1.0

- Updated for **Astroneer 1.47.12.0** (10th Anniversary Update).
- Added volume control support for the new **Composter** (`BP_Composter`).
- Added coverage for the rebuilt **Distribution Launch System (DLS)** (`BP_MS_DLS_AnchorTube`, `BP_DLS_ControlPanel`, `BP_MS_Wreck`), new printable megastructures (**Spaceport** `BP_MS_SpacePort`, **Vehicle Port** `BP_MS_VehiclePort`, **Mega-X Canister Platform** `BP_MS_X_XL_Platform`), and the root **Biodome** megastructure (`BP_MS_Biodome`).
- Improved `build_mod.py` to auto-detect `999-AstroModIntegrator_P.pak` from `%APPDATA%\r2modmanPlus-local\Astroneer\profiles`.

## 1.0.0

- Initial public release for Astroneer 1.45.1.0+.
- Added native Pause Menu ModConfig screen (`Mods -> Quiet Machines`) with **`All Machines Vol. (%)`** slider (`0–100%`) and **`Mute All Machines (Off)`** toggle.
- Added low-overhead, event-driven UE4SS Wwise (`AkComponent`) volume controller covering all base production, automation, power, and expansion machines.
- Client-side only (`sync: "client"`).
