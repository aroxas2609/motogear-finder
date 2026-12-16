"use client";

type Props = {
  values: Record<string, string>;
  onChange: (key: string, value: string) => void;
  brands?: string[];
  open: boolean;
  onToggle: () => void;
};

export function FiltersPanel({ values, onChange, open, onToggle }: Props) {
  return (
    <div className="border border-charcoal/10 bg-white">
      <button
        type="button"
        onClick={onToggle}
        className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-semibold md:hidden"
      >
        Filters
        <span>{open ? "−" : "+"}</span>
      </button>

      <div className={`${open ? "block" : "hidden"} space-y-4 px-4 pb-4 md:block md:pt-4`}>
        <Field label="Brand">
          <input
            value={values.brand || ""}
            onChange={(e) => onChange("brand", e.target.value)}
            className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            placeholder="e.g. Alpinestars"
          />
        </Field>

        <Field label="Category">
          <input
            value={values.category || ""}
            onChange={(e) => onChange("category", e.target.value)}
            className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            placeholder="Helmets, Boots…"
          />
        </Field>

        <div className="grid grid-cols-2 gap-3">
          <Field label="Size">
            <input
              value={values.size || ""}
              onChange={(e) => onChange("size", e.target.value)}
              className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            />
          </Field>
          <Field label="Colour">
            <input
              value={values.colour || ""}
              onChange={(e) => onChange("colour", e.target.value)}
              className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            />
          </Field>
        </div>

        <Field label="Condition">
          <select
            value={values.condition || ""}
            onChange={(e) => onChange("condition", e.target.value)}
            className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
          >
            <option value="">Any</option>
            <option value="new">New</option>
            <option value="used">Used</option>
            <option value="refurbished">Refurbished</option>
            <option value="open-box">Open-box</option>
          </select>
        </Field>

        <Field label="Retailer region">
          <select
            value={values.region || ""}
            onChange={(e) => onChange("region", e.target.value)}
            className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
          >
            <option value="">All</option>
            <option value="AU">Australian only</option>
            <option value="international">International</option>
            <option value="marketplace">Marketplaces</option>
          </select>
        </Field>

        <div className="grid grid-cols-2 gap-3">
          <Field label="Min AUD">
            <input
              type="number"
              value={values.min_price || ""}
              onChange={(e) => onChange("min_price", e.target.value)}
              className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            />
          </Field>
          <Field label="Max AUD">
            <input
              type="number"
              value={values.max_price || ""}
              onChange={(e) => onChange("max_price", e.target.value)}
              className="w-full border border-charcoal/15 bg-paper px-2 py-2 text-sm"
            />
          </Field>
        </div>

        <label className="flex items-center gap-2 text-sm text-charcoal/80">
          <input
            type="checkbox"
            checked={values.in_stock === "true"}
            onChange={(e) => onChange("in_stock", e.target.checked ? "true" : "")}
          />
          In stock only
        </label>
        <label className="flex items-center gap-2 text-sm text-charcoal/80">
          <input
            type="checkbox"
            checked={values.clearance === "true"}
            onChange={(e) => onChange("clearance", e.target.checked ? "true" : "")}
          />
          Clearance products
        </label>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-charcoal/45">
        {label}
      </span>
      {children}
    </label>
  );
}
