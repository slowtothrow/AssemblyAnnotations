# Assembly Annotations

Turn TechDraw balloons into live labels from your Assembly's bill of materials.
Point a balloon at a part and it automatically shows that part's BOM value, such
as its item number or name, and stays up to date. Requires FreeCAD 26.3 or newer.

![A TechDraw balloon showing a value from the Assembly BOM, with the Assembly Annotations panel](https://raw.githubusercontent.com/slowtothrow/AssemblyAnnotations/main/Resources/Media/bom-linked-balloon.png)

## Tools

- **Assembly Annotations Panel**: opens the settings panel. It stays open when
  you switch to TechDraw.
- **BOM LINKING (on/off)**: while on, each new TechDraw balloon is linked to the BOM.
- **Assembly BOM / Balloon text column**: choose the BOM and the column to show.
- **Fallback BOM item**: choose an item yourself when a part can't be identified.
- **Balloon options**: bubble shape, arrow end, scale, kink length, and text wrapping.

## How to use it

1. Create an Assembly BOM and a TechDraw page with a view of your assembly.
2. Switch to Assembly Annotations and choose the BOM and column.
3. Turn **BOM LINKING** on, switch to TechDraw, and add balloons as usual.
4. Point each arrow at a part. The panel confirms which BOM item was used.
5. Save normally. The balloon text stays linked after reopening.

## Good to know

- Only new balloons are linked. Existing balloons are not changed.
- Standard projection views are supported. Section, detail, and perspective views are not.
- If a part can't be identified with confidence, nothing is guessed. Use a
  Fallback BOM item instead.
- A balloon is linked to a specific BOM cell. Re-check balloons after adding,
  removing, or reordering BOM rows or columns.
- Uses FreeCAD's built-in Assembly BOM. No other add-ons are needed.
