import { Box, Typography } from "@mui/material";
import type { ReactNode } from "react";
import { color, fontDisplay, labelSx } from "../../theme/tokens";
import BrandMark from "../common/BrandMark";

const POINTS = [
  "Deviations, CAPA and change control in one traceable record",
  "Electronic signatures and audit trails for 21 CFR Part 11",
  "Controlled documents, training and inspection readiness",
];

/** Split layout for sign-in and sign-up: context on the left, form on the right. */
export default function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <Box sx={{ minHeight: "100vh", display: "grid", gridTemplateColumns: { xs: "1fr", md: "minmax(360px, 5fr) 7fr" }, bgcolor: color.surface }}>
      <Box
        component="aside"
        sx={{
          display: { xs: "none", md: "flex" },
          flexDirection: "column",
          justifyContent: "space-between",
          p: 5,
          bgcolor: color.sidebar,
          // Hero: emerald light pooling from the upper right, as in the Design 3 hero.
          backgroundImage: "radial-gradient(420px 320px at 80% 30%, var(--q-em-soft), transparent 70%), radial-gradient(360px 300px at 10% 100%, var(--q-glow-2), transparent 70%), linear-gradient(180deg, var(--q-hdr-from) 0%, var(--q-void) 100%)",
          borderRight: `1px solid ${color.border}`,
        }}
      >
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.25 }}>
          <BrandMark size={34} />
          <Box>
            <Typography sx={{ fontFamily: fontDisplay, fontSize: "0.9375rem", letterSpacing: "0.14em", color: color.ink, lineHeight: 1.2 }}>
              NEXGEN
            </Typography>
            <Typography sx={{ ...labelSx, letterSpacing: "0.28em", lineHeight: 1.5 }}>Pharma · QMS</Typography>
          </Box>
        </Box>

        <Box sx={{ maxWidth: 420 }}>
          <Typography sx={{ fontSize: "1.5rem", fontWeight: 600, color: color.ink, lineHeight: 1.3, letterSpacing: "-0.01em", mb: 3 }}>
            The site's system of record for quality.
          </Typography>
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none", display: "grid", gap: 1.5 }}>
            {POINTS.map((p, i) => (
              <Box component="li" key={p} sx={{ display: "flex", gap: 1.5, alignItems: "baseline" }}>
                <Typography component="span" sx={{ fontSize: "0.75rem", fontWeight: 600, color: color.accent, fontVariantNumeric: "tabular-nums", minWidth: 18 }}>
                  0{i + 1}
                </Typography>
                <Typography component="span" sx={{ fontSize: "0.875rem", color: color.textSecondary }}>
                  {p}
                </Typography>
              </Box>
            ))}
          </Box>
        </Box>

        <Typography variant="caption">© {new Date().getFullYear()} NexGen Pharma Solutions Pvt. Ltd.</Typography>
      </Box>

      <Box component="main" sx={{ display: "flex", alignItems: "center", justifyContent: "center", px: { xs: 2.5, sm: 4 }, py: 6 }}>
        <Box sx={{ width: "100%", maxWidth: 380 }}>
          <Box sx={{ display: { xs: "flex", md: "none" }, alignItems: "center", gap: 1, mb: 4 }}>
            <BrandMark size={28} />
            <Typography sx={{ fontFamily: fontDisplay, fontSize: "0.8125rem", letterSpacing: "0.14em", color: color.ink }}>NEXGEN QMS</Typography>
          </Box>
          <Typography component="h1" variant="h4" sx={{ mb: 0.5 }}>
            {title}
          </Typography>
          <Typography variant="body1" sx={{ mb: 3.5 }}>
            {subtitle}
          </Typography>
          {children}
          {footer && <Box sx={{ mt: 3, pt: 3, borderTop: `1px solid ${color.border}` }}>{footer}</Box>}
        </Box>
      </Box>
    </Box>
  );
}
