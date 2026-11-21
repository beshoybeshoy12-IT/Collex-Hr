import { cn } from "@/lib/utils";

/**
 * Collex mark, traced 1:1 from the brand PDF (vector, no changes).
 * It paints in `currentColor`: white on dark surfaces, ink in light mode
 * (the light theme remaps text-white), or any brand colour you give it.
 */
export const LOGO_VIEWBOX = "578.25 520.09 382.42 382.86";
export const LOGO_PATH =
  "M768.73 861.04 L769.60 900.95 C664.73 900.65 581.25 815.76 580.57 713.03 C580.25 663.68 599.08 618.53 630.07 584.60 L657.25 614.07 C635.10 639.45 621.36 672.32 620.57 708.24 C618.78 789.99 683.13 859.64 768.73 861.04 M958.68 711.76 L918.82 711.86 C918.01 628.74 851.72 563.43 770.69 562.70 C737.47 562.42 706.55 573.25 681.49 591.73 L654.29 562.28 C685.96 537.75 725.54 523.03 768.38 522.75 C872.08 522.09 958.22 606.15 958.68 711.76 M683.94 711.79 C685.13 760.10 722.37 796.61 768.56 797.25 C815.59 797.90 854.36 759.94 854.93 713.09 C855.50 665.87 818.51 627.19 769.66 626.22 L769.62 586.44 C839.42 586.76 894.28 642.83 894.93 710.67 C895.60 779.84 839.75 836.55 770.77 837.21 C702.00 837.87 644.53 782.42 644.18 711.92 L683.94 711.79 Z M791.88 712.03 C790.58 698.71 781.33 690.49 770.52 690.06 C758.47 689.57 748.20 699.01 747.64 710.70 C747.06 722.73 755.89 732.54 769.60 733.92 L769.49 773.49 C734.83 773.24 708.61 745.78 707.96 713.01 C707.29 678.76 734.44 650.84 768.36 650.20 C802.22 649.55 830.88 676.30 831.20 711.70 L791.88 712.03 Z";

export function LogoMark({ className, title = "Collex" }: { className?: string; title?: string }) {
  return (
    <svg viewBox={LOGO_VIEWBOX} className={cn("shrink-0", className)} role="img" aria-label={title}>
      <path fill="currentColor" d={LOGO_PATH} />
    </svg>
  );
}

/** Mark + product name, for the sidebar and other app chrome. */
export function Logo({ collapsed = false, className }: { collapsed?: boolean; className?: string }) {
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <LogoMark className="h-9 w-9 text-white" />
      {!collapsed && (
        <div className="flex items-baseline gap-1.5 overflow-hidden" dir="ltr">
          <span className="text-lg font-bold tracking-tight text-white">Collex</span>
          <span className="rounded-md bg-violet-500/15 px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-violet-300">HR</span>
        </div>
      )}
    </div>
  );
}
