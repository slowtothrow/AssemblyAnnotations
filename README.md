# Assembly Annotations

A **FreeCAD 26.3+** workbench linking newly created native TechDraw balloons
to a chosen column in a native Assembly BOM. Version 0.2.0 is a local release
candidate; it has not been submitted to the Addon Index.

![BOM-linked balloon](Resources/Media/bom-linked-balloon.png)

See the [user overview and tool descriptions](Resources/Documents/Overview.md).

## Workflow and limits

1. Create a native Assembly BOM and a TechDraw page/view in the same document.
2. Activate Assembly Annotations and choose the BOM and balloon text column.
3. Optionally select an explicit fallback BOM item.
4. Turn **BOM LINKING** on, switch to TechDraw, and create a normal balloon.
5. Confirm the resolved item/cell in the panel. Save the document normally.

The arrow position, projected edge/vertex selection, or model selection identifies
the component. Nested Parts/Bodies, repeated links, and rotated/scaled orthographic
views are supported. Duplicate identities, coincident geometry, cosmetic elements,
perspective, and section/detail views may remain unresolved; no arbitrary row is
assigned.

Text uses a native expression such as `BOM.A2`, surviving save/reopen.
**The cell address is fixed: BOM row/column reordering is not automatically
remapped.** Verify balloons after structural changes. Existing unlinked balloons
are not retroactively converted. The native Assembly workbench generates the BOM.

The panel persists across workbench changes. Linking turns off on document
activation, document closure, or panel closure, clearing cached selections.
Settings and balloon metadata are per document; command/property names remain
unchanged by the namespace migration.

## Layout and local installation

Runtime code lives in `freecad/assembly_annotations/`; `init_gui.py` registers
the workbench and defers command/UI imports. `Resources/` contains icons, the
Addon Manager overview, and screenshots. Do not add a `freecad/__init__.py` or
modify `sys.path` in runtime code.

Install the entire repository folder below the directory printed by:

```python
import os, FreeCAD
print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
```

Restart FreeCAD after installation. Replace an old installation rather than
installing legacy and namespaced copies together. On Windows, FreeCAD 26.3 uses
`%APPDATA%\FreeCAD\v26-3\Mod`, not the 1.1 user directory. A development directory
junction may point from there to the checkout; keep the checkout in place.

## Validation

From this repository root, core tests run with `python -m unittest discover -s tests -v`.
Native tests skip when FreeCAD is unavailable.

For this Windows distribution, standalone bundled Python needs its Qt plugin
directory explicitly set; this does not change global settings:

```powershell
$homeDir = 'C:\Program Files\FreeCAD 26.3'
$env:QT_PLUGIN_PATH = Join-Path $homeDir 'lib\qt6\plugins'
$env:QT_QPA_PLATFORM = 'offscreen'
& (Join-Path $homeDir 'bin\python.exe') -B -m unittest discover -s tests -v
```

Native tests cover geometry matching, ambiguity, document activation, panel
observers, live expressions, and save/reopen. Interactive placement and Undo
still need acceptance testing with representative user assemblies.

## Licensing

Code, tests, icons, documentation, and screenshots are released under the
[MIT License](LICENSE). Anyone may download, install, use, modify, and
redistribute them; keep the copyright and license notice with copies.

## Before community publication

Published at [slowtothrow/AssemblyAnnotations](https://github.com/slowtothrow/AssemblyAnnotations),
branch `main`.

Verify clean Addon Manager installation, overview/image rendering, interactive
Undo/save/reopen, and obtain independent user feedback before requesting review.
The current Index rules require a repository and codebase at least 30 days old.
Update manifest version/date for each published release and use a stable tracked
branch. Request **Addon - Addition** in [FreeCAD/Addons](https://github.com/FreeCAD/Addons/issues/new/choose),
not the legacy FreeCAD-addons repository.

Official references: [layout](https://www.freecad.org/dev/academy/topics/layout/),
[manifest](https://www.freecad.org/dev/academy/topics/manifest/),
[overview/media](https://www.freecad.org/dev/academy/guides/metadata/),
[index requirements](https://www.freecad.org/dev/academy/topics/addons-index/).
