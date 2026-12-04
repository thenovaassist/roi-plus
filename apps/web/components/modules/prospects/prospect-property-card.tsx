import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface ProspectPropertyCardProps {
  prospect: {
    estimated_value: number | null;
    equity_percent: number | null;
    ownership_years: number | null;
    sqft: number | null;
    bedrooms: number | null;
    bathrooms: number | null;
    year_built: number | null;
    last_sale_date: string | null;
    last_sale_price: number | null;
  };
}

function formatCurrency(value: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
}

export function ProspectPropertyCard({ prospect }: ProspectPropertyCardProps) {
  const items = [
    { label: "Estimated Value", value: prospect.estimated_value ? formatCurrency(prospect.estimated_value) : null },
    { label: "Equity", value: prospect.equity_percent != null ? `${prospect.equity_percent}%` : null },
    { label: "Ownership", value: prospect.ownership_years != null ? `${prospect.ownership_years} years` : null },
    { label: "Sq Ft", value: prospect.sqft?.toLocaleString() ?? null },
    { label: "Beds / Baths", value: prospect.bedrooms != null || prospect.bathrooms != null ? `${prospect.bedrooms ?? "-"} / ${prospect.bathrooms ?? "-"}` : null },
    { label: "Year Built", value: prospect.year_built?.toString() ?? null },
    { label: "Last Sale", value: prospect.last_sale_date ? `${new Date(prospect.last_sale_date).toLocaleDateString()}${prospect.last_sale_price ? ` at ${formatCurrency(prospect.last_sale_price)}` : ""}` : null },
  ].filter((item) => item.value != null);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">Property Data</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-xs text-muted-foreground">No property data available.</p>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            {items.map((item) => (
              <div key={item.label}>
                <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
                  {item.label}
                </div>
                <div className="text-sm font-medium">{item.value}</div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
