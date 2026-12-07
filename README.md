# Assembly Annotations

**Turn TechDraw balloons into live labels from your Assembly's bill of materials.**

Assembly Annotations is a FreeCAD workbench that connects TechDraw balloons to
your Assembly BOM. Turn on linking, place balloons the way you normally do, and
each balloon automatically shows the item number, part name, or any other BOM
column for the part it points at. When the BOM value changes, the balloon updates
with it.

![A TechDraw balloon showing a value from the Assembly BOM, with the Assembly Annotations panel](Resources/Media/bom-linked-balloon.png)

## What you can do

- **Label balloons from the BOM automatically.** Point a balloon's arrow at a
  part and its text is filled from the BOM row for that part.
- **Choose what the balloon shows.** Pick any BOM column: item number, name,
  part number, quantity, or your own custom columns.
- **Keep labels up to date.** Each balloon stays linked to its BOM cell, so it
  updates when the BOM value changes, including after saving and reopening.
- **Style your balloons.** Set the bubble shape, arrow end, scale, kink length,
  and text wrapping for new balloons.
- **Stay in control.** If a part can't be identified with confidence, the
  balloon is left alone instead of guessing. You can pick the BOM item yourself.

## Tools

| Tool | What it does |
|---|---|
| **Assembly Annotations Panel** | Opens the panel that holds all settings. It stays open when you switch to TechDraw. |
| **BOM LINKING (on/off)** | While on, every new TechDraw balloon is linked to the BOM. Turns off automatically when you switch documents or close the panel. |
| **Assembly BOM** | The BOM to read values from. |
| **Balloon text column** | Which BOM column appears in the balloon. |
| **Fallback BOM item** | Optional. The item to use when the arrow's target can't be identified automatically. |
| **Balloon options** | Bubble shape, arrow end, scale, kink length, and text wrapping. |

## Getting started

1. Open an assembly that has an **Assembly BOM** (Assembly workbench, then
   **Create Bill of Materials**) and a **TechDraw page** with a view of the assembly.
2. Switch to the **Assembly Annotations** workbench. The panel opens.
3. Choose your BOM and the column you want the balloons to show.
4. Turn **BOM LINKING** on.
5. Switch to **TechDraw** and add balloons as usual, pointing the arrow at a part.
6. Check the panel's status line to confirm which BOM item was used.
7. Save your document. The links are saved with it.

## Good to know

- **Only new balloons are linked.** Balloons that already exist are not changed.
- **Works with standard drawing views.** Front, top, side, isometric, and other
  projection views are supported, including rotated and scaled views.
  Section, detail, and perspective views are not.
- **Some parts may need your help.** Identical parts, overlapping edges, or
  cosmetic lines can make the target ambiguous. When that happens, the panel tells
  you and you can choose a **Fallback BOM item**.
- **Re-check balloons after reordering the BOM.** A balloon is linked to a specific
  BOM cell. Adding, removing, or reordering BOM rows or columns can change which
  value it shows.
- **Uses FreeCAD's built-in tools.** No other add-ons are required.

## Installation

**Requires FreeCAD 26.3 or newer.**

**Add-on Manager (recommended):** once listed, open **Tools → Add-on Manager**,
search for *Assembly Annotations*, click **Install**, and restart FreeCAD.

**Manual install:** download this repository (**Code → Download ZIP**), extract it,
and place the folder in your FreeCAD `Mod` folder. To find it, run this in FreeCAD's
Python console:

```python
import os, FreeCAD; print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
```

Restart FreeCAD and choose **Assembly Annotations** from the workbench list.

## Feedback and help

Found a problem or have an idea? Please
[open an issue](https://github.com/slowtothrow/AssemblyAnnotations/issues).
Attaching a small example file makes it much easier to help.

## License

Free to download, use, modify, and share under the [MIT License](LICENSE).
