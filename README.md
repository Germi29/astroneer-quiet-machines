# Quiet Machines

An **Astroneer** mod (tested on **1.47.12.0**) that adds a native **Pause Menu slider** (`Pause -> Mods -> Quiet Machines`) to lower or mute the volume of **all base machines** independently from footsteps, terrain tool, vehicles, music, ambient, and UI sound effects.

---

## Features

- **Native In-Game Slider (`0% – 100%`):** Open **Pause Menu -> Mods -> Quiet Machines** and adjust **`All Machines Vol. (%)`** in real time (default: `25%`), or toggle **`Mute All Machines (Off)`** for instant silence without losing your slider position.
- **Persistent Settings:** Automatically saves your chosen volume (`quiet_machines.cfg`) and applies it immediately when loading any save—no need to reopen the Pause Menu.
- **Covers All Base Machines:**
  - *Processing & Production:* Smelters, Chemistry Lab, Atmospheric Condenser, Soil Centrifuge, Composter, Auto Extractors, Shredders, Research Chambers, Trade & EXO Request Platforms, Crystal Refinery, Item Converters, Cauldrangea.
  - *Automation & Logistics:* Auto Arms, Large Cranes, Small/Medium/Large Printers, Tappers, Splitters, Canisters, Rail Stations & Logistics Complex (IMT).
  - *Power & Base:* Small/Medium Generators, RTGs & QT-RTGs, Wind Turbines, Solar Panels, Batteries, Oxygenators, Shelters, and Megatech / Glitchwalkers / 10th Anniversary structures (Biodome, Distribution Launch System, Printable Spaceport, Vehicle Port, Mega-X Platform, etc.).
  - *Untouched:* Player footsteps/voice, Terrain Tool, Backpack/UI sounds, Music, Ambient wind, and Player Vehicles (Rovers, VTOL, Hoverboard, Gravity Sphere, Shuttles).
- **Zero-Lag Event-Driven Design:** Uses event hooks for the Pause Menu UI and O(1) cached Wwise (`AkComponent`) volume updates.
- **Client-Side Only (`sync: "client"`):** Safe to use in multiplayer without requiring other players to install it.

## Requirements

- [Thunderstore-unreal_shimloader](https://thunderstore.io/c/astroneer/p/Thunderstore/unreal_shimloader/) (UE4SS)
- [atenfyr-AutoIntegrator](https://thunderstore.io/c/astroneer/p/atenfyr/AutoIntegrator/)

## Installation

Install directly using **r2modman**, **Thunderstore Mod Manager**, or **Gale**, then launch Astroneer with **Start modded**.

Open **Pause Menu -> Mods -> Quiet Machines** at any time to adjust machine volume live.

---

## Building from Source

Run [build_mod.py](build_mod.py) with Python 3 (stdlib only, no third-party dependencies):

```powershell
py build_mod.py
```

---

## Español

Mod para **Astroneer** (probado en **1.47.12.0**) que añade un **slider nativo en el menú de pausa** (**Pausa -> Mods -> Quiet Machines**) para regular del **0% al 100%** (o silenciar con un clic) el volumen únicamente de todas las máquinas de tu base (incluyendo el nuevo **Composter** y las megaestructuras de la actualización 10.º Aniversario), sin afectar los pasos, la herramienta de terreno, la música, el ambiente ni los vehículos.

- **Solo cliente (`sync: "client"`):** funciona en multijugador sin requerir que los demás jugadores lo instalen.
- Instalalo desde **r2modman** / **Thunderstore Mod Manager** (requiere `unreal_shimloader` y `AutoIntegrator`) e iniciá con **Start modded**.

---

*Note: Parts of the build script, Lua controller, and icon were created with AI assistance and tested in-game on Astroneer 1.47.12.0.*
