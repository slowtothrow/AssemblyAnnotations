# Assembly Annotations

Link native TechDraw balloons to values in a native Assembly bill of materials.
Requires FreeCAD 26.3 or newer.

![BOM-linked balloon and Assembly Annotations panel](https://raw.githubusercontent.com/slowtothrow/AssemblyAnnotations/main/Resources/Media/bom-linked-balloon.png)

## Tools

- **Assembly Annotations Panel** opens a dockable panel that stays available
  when you switch to TechDraw.
- **BOM Linking** enables or disables linking of newly created native balloons.
  Switching documents or closing the panel turns linking off.
- **Assembly BOM / Balloon text column** chooses the native BOM and column.
  A balloon's text is a native expression referencing that cell.
- **Fallback BOM item** explicitly selects a row when automatic ownership is
  unresolved; ambiguous geometry is never assigned an arbitrary row.
- **Balloon options** sets the bubble, leader end, scale, kink, and wrapping.

## Quick start

1. Create a native Assembly BOM and a TechDraw page with an orthographic part view.
2. Activate Assembly Annotations and choose the BOM and text column.
3. Turn **BOM LINKING** on, switch to TechDraw, and use its normal balloon command.
4. Put the arrow on a component. Read the panel status to confirm the linked item.
5. Save normally. The text expression remains live after reopening the document.

## Important limits

This is a local release candidate, not an indexed community release.
Only newly created balloons are linked. Automatic identification supports
orthographic part/projection views, not section, detail, or perspective views.
Duplicate identities and coincident geometry can require an explicit fallback.

**A linked cell address is fixed at creation. Reordering BOM rows or columns
can change its meaning.** Verify balloons after structural BOM changes.
Automatic identity-based remapping is not implemented.

No separate BillOfMaterials addon is required; this uses the built-in Assembly BOM.
