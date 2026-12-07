"""Desktop interface (Tkinter) for the Smart Cart Discount Engine.

Run from the project root directory::

    python gui.py

or double-click ``gui.pyw`` to open the window without a console.

This file is only a presentation layer. All pricing logic lives in ``src``:
the window keeps a ``Cart``, creates rules through ``DiscountFactory`` and
asks ``DiscountProcessor`` for the result, exactly as ``main.py`` does in
the console. Nothing in ``src`` knows that this window exists.
"""

from __future__ import annotations

import sys
import traceback
import tkinter as tk
from dataclasses import dataclass
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from src import (
    Cart,
    DiscountFactory,
    DiscountProcessor,
    DiscountResult,
    IDiscountRule,
    RuleStatus,
)
from src.sample_data import CATALOG, SAMPLE_CART_LINES, build_cart, build_standard_rules

CHECKED = "☑"
UNCHECKED = "☐"
ENTIRE_CART = "(entire cart)"

# Label shown in the results table and the Treeview tag that colours the row.
STATUS_DISPLAY: dict[RuleStatus, tuple[str, str]] = {
    RuleStatus.APPLIED: ("APPLIED", "applied"),
    RuleStatus.SUPERSEDED: ("SKIPPED", "superseded"),
    RuleStatus.NOT_APPLICABLE: ("N/A", "not_applicable"),
}


def money(value: float) -> str:
    """Format a number as dollars, e.g. ``$1,234.50``."""
    return f"${value:,.2f}"


@dataclass
class RuleEntry:
    """A rule shown in the window, and whether the user has switched it on."""

    rule: IDiscountRule
    enabled: bool = True


class DiscountApp(tk.Tk):
    """The main window: catalogue, cart, discount rules and the result."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Smart Cart Discount Engine")
        # Pixel sizes below are written for a 96-DPI screen and scaled up.
        self._scale = max(1.0, self.winfo_fpixels("1i") / 96)

        self.cart: Cart = build_cart(SAMPLE_CART_LINES)
        self.rule_entries: list[RuleEntry] = [RuleEntry(r) for r in build_standard_rules()]
        self.last_result: DiscountResult | None = None

        self.subtotal_var = tk.StringVar()
        self.cart_subtotal_var = tk.StringVar()
        self.discount_var = tk.StringVar()
        self.final_price_var = tk.StringVar()
        self.savings_var = tk.StringVar()
        self.capped_var = tk.StringVar()

        self._configure_style()
        self._build_layout()
        self._size_window()
        self.refresh()

    # ------------------------------------------------------------------ #
    # Setup
    # ------------------------------------------------------------------ #
    def _px(self, value: int) -> int:
        """Scale a 96-DPI pixel size to the current screen."""
        return int(value * self._scale)

    def _size_window(self) -> None:
        width = min(self._px(1220), int(self.winfo_screenwidth() * 0.9))
        height = min(self._px(900), int(self.winfo_screenheight() * 0.85))
        self.geometry(f"{width}x{height}")
        self.minsize(min(width, self._px(900)), min(height, self._px(640)))

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")

        base = tkfont.nametofont("TkDefaultFont")
        self.bold_font = base.copy()
        self.bold_font.configure(weight="bold")
        self.big_font = base.copy()
        self.big_font.configure(size=base.cget("size") + 5, weight="bold")

        style.configure("Treeview", rowheight=base.metrics("linespace") + self._px(8))
        style.configure("Treeview.Heading", font=self.bold_font)
        style.configure("Section.TLabelframe.Label", font=self.bold_font)
        style.configure("Total.TLabel", font=self.big_font, foreground="#1a5e20")
        style.configure("Bold.TLabel", font=self.bold_font)
        style.configure("Hint.TLabel", foreground="#666666")
        style.configure("Warning.TLabel", foreground="#b3261e")

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=self._px(10))
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1, uniform="top")
        root.columnconfigure(1, weight=1, uniform="top")
        root.rowconfigure(0, weight=3)
        root.rowconfigure(1, weight=3)
        root.rowconfigure(2, weight=5)

        gap = self._px(6)
        self._build_catalog(root).grid(row=0, column=0, sticky="nsew", padx=(0, gap), pady=(0, gap))
        self._build_cart(root).grid(row=0, column=1, sticky="nsew", padx=(gap, 0), pady=(0, gap))
        self._build_rules(root).grid(row=1, column=0, columnspan=2, sticky="nsew", pady=gap)
        self._build_results(root).grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(gap, 0))

    def _section(self, parent: tk.Misc, title: str) -> ttk.Labelframe:
        frame = ttk.Labelframe(parent, text=f" {title} ", style="Section.TLabelframe",
                               padding=self._px(8))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        return frame

    def _tree(
        self,
        parent: tk.Misc,
        columns: list[tuple[str, str, int, str]],
        *,
        tree_column: tuple[str, int] | None = None,
    ) -> ttk.Treeview:
        """Create a Treeview with a vertical scrollbar in row 0 of ``parent``.

        ``columns`` holds ``(id, heading, width, anchor)`` tuples. Pass
        ``tree_column=(heading, width)`` to show the indented tree column.
        """
        holder = ttk.Frame(parent)
        holder.grid(row=0, column=0, columnspan=2, sticky="nsew")
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            holder,
            columns=[c[0] for c in columns],
            show="tree headings" if tree_column else "headings",
            selectmode="browse",
            height=4,
        )
        if tree_column:
            heading, width = tree_column
            tree.heading("#0", text=heading, anchor="w")
            tree.column("#0", width=self._px(width), minwidth=self._px(60), stretch=True)
        for column_id, heading, width, anchor in columns:
            tree.heading(column_id, text=heading, anchor=anchor)
            tree.column(column_id, width=self._px(width), minwidth=self._px(40),
                        anchor=anchor, stretch=anchor == "w")

        scrollbar = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        return tree

    # ------------------------------------------------------------------ #
    # Sections
    # ------------------------------------------------------------------ #
    def _build_catalog(self, parent: tk.Misc) -> ttk.Labelframe:
        frame = self._section(parent, "Catalogue")
        self.catalog_tree = self._tree(frame, [
            ("name", "Product", 190, "w"),
            ("category", "Category", 100, "w"),
            ("price", "Price", 90, "e"),
        ])
        for product in CATALOG.values():
            self.catalog_tree.insert("", "end", iid=product.id,
                                     values=(product.name, product.category, money(product.price)))
        self.catalog_tree.bind("<Double-1>", lambda _e: self.add_selected_to_cart())

        controls = ttk.Frame(frame)
        controls.grid(row=1, column=0, sticky="ew", pady=(self._px(8), 0))
        ttk.Label(controls, text="Quantity:").pack(side="left")
        self.quantity_spin = ttk.Spinbox(controls, from_=1, to=999, width=5)
        self.quantity_spin.set("1")
        self.quantity_spin.pack(side="left", padx=self._px(6))
        ttk.Button(controls, text="Add to Cart", command=self.add_selected_to_cart).pack(side="left")
        ttk.Label(controls, text="Tip: double-click a product to add it.",
                  style="Hint.TLabel").pack(side="right")
        return frame

    def _build_cart(self, parent: tk.Misc) -> ttk.Labelframe:
        frame = self._section(parent, "Cart")
        self.cart_tree = self._tree(frame, [
            ("product", "Product", 180, "w"),
            ("qty", "Qty", 50, "center"),
            ("unit", "Unit price", 90, "e"),
            ("total", "Line total", 100, "e"),
        ])

        controls = ttk.Frame(frame)
        controls.grid(row=1, column=0, sticky="ew", pady=(self._px(8), 0))
        for text, command in (
            ("Remove One", self.remove_one),
            ("Remove Line", self.remove_line),
            ("Clear Cart", self.clear_cart),
            ("Load Sample Cart", self.load_sample_cart),
        ):
            ttk.Button(controls, text=text, command=command).pack(side="left", padx=(0, self._px(4)))
        ttk.Label(controls, textvariable=self.cart_subtotal_var,
                  style="Bold.TLabel").pack(side="right")
        return frame

    def _build_rules(self, parent: tk.Misc) -> ttk.Labelframe:
        frame = self._section(parent, "Discount Rules")
        self.rules_tree = self._tree(frame, [
            ("on", "On", 45, "center"),
            ("name", "Rule", 170, "w"),
            ("group", "Group", 90, "w"),
            ("type", "Type", 170, "w"),
            ("description", "Description", 330, "w"),
        ])
        self.rules_tree.tag_configure("disabled", foreground="#9e9e9e")
        self.rules_tree.bind("<Button-1>", self._on_rules_click)
        self.rules_tree.bind("<space>", lambda _e: self._toggle_selected_rule())

        controls = ttk.Frame(frame)
        controls.grid(row=1, column=0, sticky="ew", pady=(self._px(8), 0))
        for text, command in (
            ("New Rule...", self.open_new_rule_dialog),
            ("Delete Rule", self.delete_selected_rule),
            ("Reset Rules", self.reset_rules),
        ):
            ttk.Button(controls, text=text, command=command).pack(side="left", padx=(0, self._px(4)))
        ttk.Label(
            controls,
            text=f"Click {UNCHECKED} to switch a rule on or off. Stackable rules add up; "
                 "only the best exclusive rule is applied.",
            style="Hint.TLabel",
        ).pack(side="right")
        return frame

    def _build_results(self, parent: tk.Misc) -> ttk.Labelframe:
        frame = self._section(parent, "Result")
        self.results_tree = self._tree(frame, [
            ("status", "Status", 95, "center"),
            ("group", "Group", 90, "w"),
            ("amount", "Amount", 100, "e"),
            ("note", "   Reason", 360, "w"),
        ], tree_column=("Rule", 230))
        self.results_tree.tag_configure("applied", foreground="#1a5e20")
        self.results_tree.tag_configure("superseded", foreground="#b26a00")
        self.results_tree.tag_configure("not_applicable", foreground="#9e9e9e")
        self.results_tree.tag_configure("child", foreground="#555555")

        totals = ttk.Frame(frame)
        totals.grid(row=1, column=0, sticky="ew", pady=(self._px(10), 0))
        totals.columnconfigure(2, weight=1)
        rows = (
            ("Subtotal:", self.subtotal_var, "TLabel"),
            ("Total discount:", self.discount_var, "TLabel"),
            ("Final price:", self.final_price_var, "Total.TLabel"),
        )
        for row, (label, variable, style) in enumerate(rows):
            ttk.Label(totals, text=label, style="Bold.TLabel").grid(row=row, column=0, sticky="w")
            ttk.Label(totals, textvariable=variable, style=style).grid(
                row=row, column=1, sticky="e", padx=(self._px(16), 0))
        ttk.Label(totals, textvariable=self.savings_var, style="Bold.TLabel").grid(
            row=0, column=2, sticky="e")
        ttk.Label(totals, textvariable=self.capped_var, style="Warning.TLabel").grid(
            row=1, column=2, sticky="e")
        return frame

    # ------------------------------------------------------------------ #
    # Refreshing the views
    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        """Redraw the cart and rules, then recalculate the result."""
        self._refresh_cart()
        self._refresh_rules()
        self.recalculate()

    def _refresh_cart(self) -> None:
        selected = self.cart_tree.selection()
        self.cart_tree.delete(*self.cart_tree.get_children())
        for item in self.cart:
            p = item.product
            self.cart_tree.insert("", "end", iid=p.id, values=(
                p.name, item.quantity, money(p.price), money(item.total_price)))
        if selected and self.cart_tree.exists(selected[0]):
            self.cart_tree.selection_set(selected[0])
        units = self.cart.total_quantity
        self.cart_subtotal_var.set(
            f"{units} item{'s' if units != 1 else ''}  |  Subtotal: {money(self.cart.subtotal)}")

    def _refresh_rules(self) -> None:
        selected = self.rules_tree.selection()
        self.rules_tree.delete(*self.rules_tree.get_children())
        for index, entry in enumerate(self.rule_entries):
            rule = entry.rule
            self.rules_tree.insert(
                "", "end", iid=str(index),
                values=(
                    CHECKED if entry.enabled else UNCHECKED,
                    rule.name,
                    "stackable" if rule.is_stackable else "exclusive",
                    type(rule).__name__,
                    rule.describe(),
                ),
                tags=() if entry.enabled else ("disabled",),
            )
        if selected and self.rules_tree.exists(selected[0]):
            self.rules_tree.selection_set(selected[0])

    def recalculate(self) -> DiscountResult:
        """Run the processor over the switched-on rules and show the result."""
        active_rules = [entry.rule for entry in self.rule_entries if entry.enabled]
        result = DiscountProcessor(active_rules).process(self.cart)
        self.last_result = result
        self._show_result(result)
        return result

    def _show_result(self, result: DiscountResult) -> None:
        tree = self.results_tree
        tree.delete(*tree.get_children())
        for outcome in result.outcomes:
            label, tag = STATUS_DISPLAY[outcome.status]
            group = "stackable" if outcome.is_stackable else "exclusive"
            row = tree.insert("", "end", text=outcome.rule_name, open=True, tags=(tag,),
                              values=(label, group, money(outcome.amount), f"   {outcome.note}"))
            # Composite rules: show each child under its parent, indented by depth.
            parents = {0: row}
            for line in outcome.breakdown[1:]:
                child = tree.insert(parents[line.depth - 1], "end", text=line.name, open=True,
                                    tags=("child",),
                                    values=("", "", money(line.amount), f"   {line.description}"))
                parents[line.depth] = child

        if not result.outcomes:
            tree.insert("", "end", text="No rules are switched on.", tags=("not_applicable",))

        self.subtotal_var.set(money(result.subtotal))
        self.discount_var.set(f"-{money(result.total_discount)}")
        self.final_price_var.set(money(result.final_price))
        if result.total_discount > 0:
            self.savings_var.set(f"You save {result.savings_percentage:g}% on this order.")
        elif self.cart.is_empty:
            self.savings_var.set("The cart is empty.")
        else:
            self.savings_var.set("No discounts apply to this cart.")
        self.capped_var.set(
            "Discounts exceeded the subtotal and were capped." if result.capped else "")

    # ------------------------------------------------------------------ #
    # Cart actions
    # ------------------------------------------------------------------ #
    def add_selected_to_cart(self) -> None:
        selection = self.catalog_tree.selection()
        if not selection:
            messagebox.showinfo("Add to Cart", "Select a product in the catalogue first.",
                                parent=self)
            return
        try:
            quantity = int(self.quantity_spin.get())
            self.cart.add_item(CATALOG[selection[0]], quantity)
        except ValueError:
            messagebox.showerror("Add to Cart", "Quantity must be a whole number of 1 or more.",
                                 parent=self)
            return
        self.cart_tree.selection_set(())
        self.refresh()
        self.cart_tree.selection_set(selection[0])
        self.cart_tree.see(selection[0])

    def _selected_cart_product(self) -> str | None:
        selection = self.cart_tree.selection()
        if not selection:
            messagebox.showinfo("Cart", "Select a line in the cart first.", parent=self)
            return None
        return selection[0]

    def remove_one(self) -> None:
        product_id = self._selected_cart_product()
        if product_id is not None:
            self.cart.remove_item(product_id, 1)
            self.refresh()

    def remove_line(self) -> None:
        product_id = self._selected_cart_product()
        if product_id is not None:
            self.cart.remove_item(product_id)
            self.refresh()

    def clear_cart(self) -> None:
        self.cart.clear()
        self.refresh()

    def load_sample_cart(self) -> None:
        self.cart = build_cart(SAMPLE_CART_LINES)
        self.refresh()

    # ------------------------------------------------------------------ #
    # Rule actions
    # ------------------------------------------------------------------ #
    def _on_rules_click(self, event: tk.Event) -> None:
        tree = self.rules_tree
        if tree.identify_region(event.x, event.y) == "cell" and tree.identify_column(event.x) == "#1":
            row = tree.identify_row(event.y)
            if row:
                self.toggle_rule(int(row))

    def _toggle_selected_rule(self) -> None:
        selection = self.rules_tree.selection()
        if selection:
            self.toggle_rule(int(selection[0]))

    def toggle_rule(self, index: int) -> None:
        """Switch the rule at ``index`` on or off."""
        entry = self.rule_entries[index]
        entry.enabled = not entry.enabled
        self.refresh()
        self.rules_tree.selection_set(str(index))

    def add_rule(self, rule: IDiscountRule) -> None:
        """Add a rule to the list, switched on."""
        self.rule_entries.append(RuleEntry(rule))
        self.refresh()
        self.rules_tree.selection_set(str(len(self.rule_entries) - 1))
        self.rules_tree.see(str(len(self.rule_entries) - 1))

    def open_new_rule_dialog(self) -> None:
        existing = {entry.rule.name.casefold() for entry in self.rule_entries}
        categories = sorted({p.category for p in CATALOG.values()})
        dialog = NewRuleDialog(self, existing, categories)
        self.wait_window(dialog)
        if dialog.result is not None:
            self.add_rule(dialog.result)

    def delete_selected_rule(self) -> None:
        selection = self.rules_tree.selection()
        if not selection:
            messagebox.showinfo("Delete Rule", "Select a rule first.", parent=self)
            return
        entry = self.rule_entries[int(selection[0])]
        if messagebox.askyesno("Delete Rule", f"Delete the rule '{entry.rule.name}'?", parent=self):
            self.rule_entries.remove(entry)
            self.rules_tree.selection_set(())
            self.refresh()

    def reset_rules(self) -> None:
        self.rule_entries = [RuleEntry(r) for r in build_standard_rules()]
        self.rules_tree.selection_set(())
        self.refresh()

    # ------------------------------------------------------------------ #
    # Errors
    # ------------------------------------------------------------------ #
    def report_callback_exception(self, exc, val, tb) -> None:  # noqa: ANN001 - Tk signature
        """Show unexpected errors in a dialog (gui.pyw has no console)."""
        if sys.stderr is not None:
            traceback.print_exception(exc, val, tb)
        messagebox.showerror("Unexpected error", f"{exc.__name__}: {val}", parent=self)


class NewRuleDialog(tk.Toplevel):
    """A dialog that creates a percentage or threshold rule through the factory."""

    TYPES = ("percentage", "threshold")

    def __init__(self, parent: DiscountApp, existing_names: set[str], categories: list[str]) -> None:
        super().__init__(parent)
        self.title("New Discount Rule")
        self.resizable(False, False)
        self.transient(parent)
        self.result: IDiscountRule | None = None
        self._existing = existing_names
        px = parent._px

        body = ttk.Frame(self, padding=px(14))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        self.type_var = tk.StringVar(value="percentage")
        self.name_var = tk.StringVar()
        self.stackable_var = tk.BooleanVar(value=True)
        self.percentage_var = tk.StringVar(value="10")
        self.category_var = tk.StringVar(value=ENTIRE_CART)
        self.threshold_var = tk.StringVar(value="100")
        self.amount_var = tk.StringVar(value="10")

        pad = {"pady": px(4)}
        ttk.Label(body, text="Type:").grid(row=0, column=0, sticky="w", **pad)
        type_box = ttk.Combobox(body, textvariable=self.type_var, values=self.TYPES,
                                state="readonly", width=24)
        type_box.grid(row=0, column=1, sticky="ew", **pad)
        type_box.bind("<<ComboboxSelected>>", lambda _e: self._show_type_fields())

        ttk.Label(body, text="Name:").grid(row=1, column=0, sticky="w", **pad)
        name_entry = ttk.Entry(body, textvariable=self.name_var, width=26)
        name_entry.grid(row=1, column=1, sticky="ew", **pad)

        # Fields for a percentage rule.
        self.percentage_fields = ttk.Frame(body)
        self.percentage_fields.columnconfigure(1, weight=1)
        ttk.Label(self.percentage_fields, text="Percentage off:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(self.percentage_fields, textvariable=self.percentage_var, width=10).grid(
            row=0, column=1, sticky="w", padx=(px(8), 0), **pad)
        ttk.Label(self.percentage_fields, text="Applies to:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Combobox(self.percentage_fields, textvariable=self.category_var,
                     values=[ENTIRE_CART, *categories], state="readonly", width=18).grid(
            row=1, column=1, sticky="w", padx=(px(8), 0), **pad)

        # Fields for a threshold rule.
        self.threshold_fields = ttk.Frame(body)
        self.threshold_fields.columnconfigure(1, weight=1)
        ttk.Label(self.threshold_fields, text="Minimum subtotal ($):").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(self.threshold_fields, textvariable=self.threshold_var, width=10).grid(
            row=0, column=1, sticky="w", padx=(px(8), 0), **pad)
        ttk.Label(self.threshold_fields, text="Amount off ($):").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(self.threshold_fields, textvariable=self.amount_var, width=10).grid(
            row=1, column=1, sticky="w", padx=(px(8), 0), **pad)

        ttk.Checkbutton(body, text="Stackable (adds to other discounts)",
                        variable=self.stackable_var).grid(row=3, column=0, columnspan=2, sticky="w", **pad)
        ttk.Label(body, text="Unticked: exclusive, competes with other exclusive rules.",
                  style="Hint.TLabel").grid(row=4, column=0, columnspan=2, sticky="w")

        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(px(12), 0))
        ttk.Button(buttons, text="Create", command=self._create).pack(side="left", padx=(0, px(6)))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left")

        self._show_type_fields()
        self.bind("<Return>", lambda _e: self._create())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.grab_set()
        name_entry.focus_set()

    def _show_type_fields(self) -> None:
        if self.type_var.get() == "percentage":
            self.threshold_fields.grid_remove()
            self.percentage_fields.grid(row=2, column=0, columnspan=2, sticky="ew")
        else:
            self.percentage_fields.grid_remove()
            self.threshold_fields.grid(row=2, column=0, columnspan=2, sticky="ew")

    def _number(self, variable: tk.StringVar, label: str) -> float | None:
        try:
            return float(variable.get().strip().lstrip("$").replace(",", ""))
        except ValueError:
            messagebox.showerror("New Rule", f"{label} must be a number.", parent=self)
            return None

    def _create(self) -> None:
        name = self.name_var.get().strip()
        if name.casefold() in self._existing:
            messagebox.showerror("New Rule", f"A rule named '{name}' already exists.", parent=self)
            return

        rule_type = self.type_var.get()
        params: dict[str, object] = {"name": name, "is_stackable": self.stackable_var.get()}
        if rule_type == "percentage":
            percentage = self._number(self.percentage_var, "Percentage")
            if percentage is None:
                return
            params["percentage"] = percentage
            category = self.category_var.get()
            if category != ENTIRE_CART:
                params["category"] = category
        else:
            threshold = self._number(self.threshold_var, "Minimum subtotal")
            amount = self._number(self.amount_var, "Amount off")
            if threshold is None or amount is None:
                return
            params["threshold"] = threshold
            params["amount"] = amount

        try:
            # The factory builds the right class from the type name.
            self.result = DiscountFactory.create(rule_type, **params)
        except (ValueError, TypeError) as exc:
            messagebox.showerror("New Rule", str(exc), parent=self)
            return
        self.destroy()


def _enable_high_dpi() -> None:
    """Ask Windows for sharp (not blurry) rendering on scaled displays."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def main() -> None:
    """Open the window and run until it is closed."""
    _enable_high_dpi()
    app = DiscountApp()
    app.mainloop()


if __name__ == "__main__":
    main()
