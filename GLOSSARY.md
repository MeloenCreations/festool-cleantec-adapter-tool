# Vacuum Adapter Shop

The configurator and direct-to-print shop at `apps.meloencreations.com/vacuum` for custom 3D-printed PETG vacuum hose adapters.

## Language

**Adapter**:
A single custom vacuum hose coupling joining a **Top End** and a **Bottom End** through a straight or bent transition, printed in PETG or downloaded as a personal-use STL.
_Avoid_: Fitting, nozzle, part

**Top End**:
The upper **End** of an **Adapter**, which may be a **Named Connector** or a **Sized Tube**.
_Avoid_: Top style, socket (when referring generally to any top end)

**Bottom End**:
The lower **End** of an **Adapter**, always a **Sized Tube** that rests on the print bed.
_Avoid_: Base, outlet

**Named Connector**:
A modelled brand-specific **End** with fixed mating geometry (in Phase 1: the female **CLEANTEC Socket** and the male **Dyson V6 Tip**). A **Named Connector** is never published until a physical fit test on the H2D has passed.
_Avoid_: Brand adapter, proprietary end

**CLEANTEC Socket**:
A female **Named Connector** (`36.2 mm` nominal bore) with three internal twist-lock shelves that accepts a Festool **D27** bayonet hose plug (H2D fit-tested at `0.2 mm` print allowance; D36 is a separate Phase 2 size).
_Avoid_: Festool plug, CLEANTEC male, D36 socket

**Dyson V6 Tip**:
A male **Named Connector** with an outer retaining groove matching Dyson V6 / DC35 / DC45 / DC52 / DC58 / DC59 tools; incompatible with Dyson V7 and newer.
_Avoid_: Dyson tip (unqualified), Dyson cordless tip

**Sized Tube**:
A plain cylindrical **End** defined by a nominal diameter, a **Fit Face**, and an engagement length.
_Avoid_: Plain end, round connector

**Fit Face**:
Which surface of a **Sized Tube** the customer's measurement defines: `slides over` (inner diameter of the tube) or `slides in` (outer diameter of the tube).
_Avoid_: Measurement type, ID/OD only (in customer-facing copy)

**Preset**:
A config-table starting point grouped under Workshop, Household, or Cordless that pre-fills both **Ends** with suggested values and prompts the customer to measure their own hose or port.
_Avoid_: Template, fixed SKU

**Configuration**:
The complete, validated set of parameters describing an **Adapter** (both **Ends**, print allowance, wall thickness, alignment, bend angle, stopper, and optional **Preset** origin), representable in the page URL.
_Avoid_: Spec, state, form values

**Customized**:
A flag on a **Configuration** or **Order** indicating the customer modified a **Preset**'s suggested dimensions while preserving both the original **Preset** identity and the final measurements.
_Avoid_: Modified preset, bespoke

**Order**:
A paid print job for one or more identical **Adapters** storing the immutable **Configuration**, **Customized** flag, quantity, price (incl. 21% VAT), shipping details, language (`nl` or `en`), lifecycle status (`paid`, `printing`, `posted`, or `reprint`), and its **Production File**.
_Avoid_: Purchase, checkout, transaction

**Production File**:
The server-rendered STL or 3MF mesh generated after an **Order** is paid, named with the **Order** ID and archived alongside its OpenSCAD parameters for workshop printing.
_Avoid_: Download file, preview mesh

**Discount Code**:
A code the workshop creates that lowers the adapter subtotal of one **Order** or makes its shipping free, optionally limited by minimum order, number of uses, or last valid day. A gift code is a **Discount Code** that works once; it holds no balance.
_Avoid_: Voucher, coupon, gift card
