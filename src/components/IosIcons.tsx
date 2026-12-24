import type { SVGProps } from "react";

/** Standard SVG props, plus the square-size shorthand used by the app. */
export type IosIconProps = SVGProps<SVGSVGElement> & {
  size?: number | string;
};

type IconPath = string | {
  readonly d: string;
  readonly fill?: string;
  readonly stroke?: string;
  readonly opacity?: number;
};

/**
 * R4 precision line symbols: shared 24px grid, 1.65 default stroke, round caps and joins.
 * Primary silhouettes sit on an 18-19px optical frame (roughly 3..21) with 45-degree diagonals
 * and integer or half-pixel key coordinates so 14-16px renders stay crisp.
 * Original Inkstone artwork (independently drawn, not Apple or Lucide assets).
 * SVG props (including React 19 refs) pass through; explicit attributes override defaults.
 */
function createIcon(name: string, paths: readonly IconPath[]) {
  function Icon({
    size = 24,
    strokeWidth = 1.65,
    color = "currentColor",
    children,
    ...svgProps
  }: IosIconProps) {
    return (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        color={color}
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden={true}
        focusable="false"
        {...svgProps}
      >
        {paths.map((path, index) => (
          typeof path === "string"
            ? <path key={index} d={path} />
            : <path key={index} {...path} />
        ))}
        {children}
      </svg>
    );
  }

  Icon.displayName = name;
  return Icon;
}

// Shared geometric primitives on the 24px grid (computed once at module load).
const circleOutline = "M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0Z";
const documentOutline = "M6.8 3H14L19 8V19.2A1.8 1.8 0 0 1 17.2 21H6.8A1.8 1.8 0 0 1 5 19.2V4.8A1.8 1.8 0 0 1 6.8 3Z";
const documentFold = "M14 3v5h5";
const folderOutline = "M5 4.5H10L12.2 7.5H19A2 2 0 0 1 21 9.5V17.5A2 2 0 0 1 19 19.5H5A2 2 0 0 1 3 17.5V6.5A2 2 0 0 1 5 4.5Z";
const panelOutline = "M5.2 4.5H18.8A2.2 2.2 0 0 1 21 6.7V17.3A2.2 2.2 0 0 1 18.8 19.5H5.2A2.2 2.2 0 0 1 3 17.3V6.7A2.2 2.2 0 0 1 5.2 4.5Z";
const checkedCircle: readonly IconPath[] = [circleOutline, "M8.5 12l2.5 2.5L16 9.5"];

export const AlignLeft = createIcon("AlignLeft", [
  "M3.5 6h17",
  "M3.5 12h11",
  "M3.5 18h17",
]);

export const AlignCenter = createIcon("AlignCenter", [
  "M5 6h14",
  "M3.5 12h17",
  "M5 18h14",
]);

export const AlignRight = createIcon("AlignRight", [
  "M3.5 6h17",
  "M9.5 12h11",
  "M3.5 18h17",
]);

export const AlertCircle = createIcon("AlertCircle", [
  "M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0Z",
  "M12 7.5v5.5",
  "M12 16.5h.01",
]);

export const ArrowDown = createIcon("ArrowDown", ["M12 3.5v17", "M6 14.5l6 6 6-6"]);

export const ArrowLeft = createIcon("ArrowLeft", ["M20.5 12h-17", "M9.5 6 3.5 12l6 6"]);

export const ArrowRight = createIcon("ArrowRight", ["M3.5 12h17", "M14.5 6l6 6-6 6"]);

export const ArrowUp = createIcon("ArrowUp", ["M12 20.5v-17", "M6 9.5l6-6 6 6"]);

export const ArrowUpRight = createIcon("ArrowUpRight", ["M6.5 17.5l11-11", "M7.5 6.5h10v10"]);

export const BookOpen = createIcon("BookOpen", ["M12 6.5C10 4.8 6.8 4.3 3.5 5v13.5c3.3-.7 6.5-.2 8.5 1.5 2-1.7 5.2-2.2 8.5-1.5V5c-3.3-.7-6.5-.2-8.5 1.5Z", "M12 6.5V20"]);

export const CheckCircle2 = createIcon("CheckCircle2", checkedCircle);
export const ChevronDown = createIcon("ChevronDown", ["M6.5 9.5 12 15l5.5-5.5"]);

export const ChevronRight = createIcon("ChevronRight", ["M9.5 6.5 15 12l-5.5 5.5"]);

export const CircleCheck = createIcon("CircleCheck", checkedCircle);
export const Clock3 = createIcon("Clock3", ["M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0Z", "M12 7v5h4.5"]);

export const Command = createIcon("Command", ["M15 6v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3Z"]);

export const CornerDownLeft = createIcon("CornerDownLeft", ["M19.5 4.5v7a4 4 0 0 1-4 4H3.5", "M8 11.5 3.5 16 8 20.5"]);

export const Download = createIcon("Download", [
  "M12 3.5V15",
  "M7.5 10.5 12 15l4.5-4.5",
  "M3.5 15v3.5a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2V15",
]);

export const ExternalLink = createIcon("ExternalLink", [
  "M20 13.5v3.5a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 17V6A2.5 2.5 0 0 1 6 3.5h3.5",
  "M10 14l10.5-10.5",
  "M14.5 3.5h6v6",
]);

export const Eye = createIcon("Eye", ["M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12", "M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z"]);

export const FileCode2 = createIcon("FileCode2", [
  "M6.8 3H14L19 8V19.2A1.8 1.8 0 0 1 17.2 21H6.8A1.8 1.8 0 0 1 5 19.2V4.8A1.8 1.8 0 0 1 6.8 3Z",
  "M14 3v5h5",
  "M10 12.5 8 14.5l2 2",
  "M14 12.5l2 2-2 2",
]);

export const FilePlus2 = createIcon("FilePlus2", [
  "M6.8 3H14L19 8V19.2A1.8 1.8 0 0 1 17.2 21H6.8A1.8 1.8 0 0 1 5 19.2V4.8A1.8 1.8 0 0 1 6.8 3Z",
  "M14 3v5h5",
  "M12 12v5",
  "M9.5 14.5h5",
]);

export const FileText = createIcon("FileText", [
  "M6.8 3H14L19 8V19.2A1.8 1.8 0 0 1 17.2 21H6.8A1.8 1.8 0 0 1 5 19.2V4.8A1.8 1.8 0 0 1 6.8 3Z",
  "M14 3v5h5",
  "M8.5 12.5h7",
  "M8.5 16.5h4.5",
]);

export const FileType2 = createIcon("FileType2", [
  "M6.8 3H14L19 8V19.2A1.8 1.8 0 0 1 17.2 21H6.8A1.8 1.8 0 0 1 5 19.2V4.8A1.8 1.8 0 0 1 6.8 3Z",
  "M14 3v5h5",
  "M9 17.5l3-6 3 6",
  "M10 15.5h4",
]);

export const Folder = createIcon("Folder", ["M5 4.5H10L12.2 7.5H19A2 2 0 0 1 21 9.5V17.5A2 2 0 0 1 19 19.5H5A2 2 0 0 1 3 17.5V6.5A2 2 0 0 1 5 4.5Z"]);

export const FolderOpen = createIcon("FolderOpen", [
  "M5.4 13.6L7.22 11.26Q8.2 10 9.8 10L18.97 10Q19.6 10 19.98 10.5L20.12 10.7Q20.5 11.2 20.38 11.82L19.1 18.43Q18.8 20 17.2 20L5.1 20Q3.5 20 3.5 18.4L3.5 6.1Q3.5 4.5 5.1 4.5L8.6 4.5Q10 4.5 10.92 5.55L11.28 5.95Q12.2 7 13.6 7L19.83 7Q20.5 7 20.5 7.67L20.5 8.6",
]);

export const FolderPlus = createIcon("FolderPlus", [
  "M5 4.5H10L12.2 7.5H19A2 2 0 0 1 21 9.5V17.5A2 2 0 0 1 19 19.5H5A2 2 0 0 1 3 17.5V6.5A2 2 0 0 1 5 4.5Z",
  "M12 11v5",
  "M9.5 13.5h5",
]);

export const Grid2X2 = createIcon("Grid2X2", [
  "M4.4 3H9.1A1.4 1.4 0 0 1 10.5 4.4V9.1A1.4 1.4 0 0 1 9.1 10.5H4.4A1.4 1.4 0 0 1 3 9.1V4.4A1.4 1.4 0 0 1 4.4 3Z",
  "M14.9 3H19.6A1.4 1.4 0 0 1 21 4.4V9.1A1.4 1.4 0 0 1 19.6 10.5H14.9A1.4 1.4 0 0 1 13.5 9.1V4.4A1.4 1.4 0 0 1 14.9 3Z",
  "M4.4 13.5H9.1A1.4 1.4 0 0 1 10.5 14.9V19.6A1.4 1.4 0 0 1 9.1 21H4.4A1.4 1.4 0 0 1 3 19.6V14.9A1.4 1.4 0 0 1 4.4 13.5Z",
  "M14.9 13.5H19.6A1.4 1.4 0 0 1 21 14.9V19.6A1.4 1.4 0 0 1 19.6 21H14.9A1.4 1.4 0 0 1 13.5 19.6V14.9A1.4 1.4 0 0 1 14.9 13.5Z",
]);

export const HardDrive = createIcon("HardDrive", [
  "M7.3 4.5h9.4l3.8 8v5.5a2 2 0 0 1-2 2H5.5a2 2 0 0 1-2-2v-5.5l3.8-8Z",
  "M3.5 12.5h17",
  "M15.5 16.3h3",
]);

export const Info = createIcon("Info", [
  "M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0Z",
  "M12 11v5.5",
  "M12 7.5h.01",
]);

export const Keyboard = createIcon("Keyboard", [
  "M4.95 5H19.05A2.2 2.2 0 0 1 21.25 7.2V16.8A2.2 2.2 0 0 1 19.05 19H4.95A2.2 2.2 0 0 1 2.75 16.8V7.2A2.2 2.2 0 0 1 4.95 5Z",
  "M6 9.2h.01",
  "M9 9.2h.01",
  "M12 9.2h.01",
  "M15 9.2h.01",
  "M18 9.2h.01",
  "M7.5 14.8h9",
]);

export const ListTree = createIcon("ListTree", [
  "M3.5 5h17",
  "M3.5 3v6.5a2.5 2.5 0 0 0 2.5 2.5h14.5",
  "M3.5 9.5v7a2.5 2.5 0 0 0 2.5 2.5h14.5",
]);

export const LockKeyhole = createIcon("LockKeyhole", [
  "M6 10.5H18A2 2 0 0 1 20 12.5V19A2 2 0 0 1 18 21H6A2 2 0 0 1 4 19V12.5A2 2 0 0 1 6 10.5Z",
  "M7.5 10.5V7a4.5 4.5 0 0 1 9 0v3.5",
  "M12 14v3",
]);

export const Maximize2 = createIcon("Maximize2", [
  "M14 3.5h6.5V10",
  "M20.5 3.5 13.5 10.5",
  "M10 20.5H3.5V14",
  "M3.5 20.5l7-7",
]);

export const Minimize2 = createIcon("Minimize2", [
  "M13.5 4v6.5H20",
  "M20.5 3.5l-7 7",
  "M10.5 20v-6.5H4",
  "M3.5 20.5l7-7",
]);

export const Minus = createIcon("Minus", ["M5 12h14"]);

export const Moon = createIcon("Moon", ["M12 3A6.364 6.364 0 0 0 21 12 9 9 0 1 1 12 3Z"]);

export const MoreHorizontal = createIcon("MoreHorizontal", [
  { d: "M3.6 12a1.4 1.4 0 1 0 2.8 0a1.4 1.4 0 1 0 -2.8 0Z M10.6 12a1.4 1.4 0 1 0 2.8 0a1.4 1.4 0 1 0 -2.8 0Z M17.6 12a1.4 1.4 0 1 0 2.8 0a1.4 1.4 0 1 0 -2.8 0Z", fill: "currentColor", stroke: "none" },
]);

export const NotebookPen = createIcon("NotebookPen", [
  "M18 10V5.5a2 2 0 0 0-2-2H5.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h4.5",
  "M7 3.5v17",
  "M12.03 19.57L15.49 18.8L21.57 12.71L18.89 10.03L12.8 16.11Z",
]);

export const PanelLeft = createIcon("PanelLeft", ["M5.2 4.5H18.8A2.2 2.2 0 0 1 21 6.7V17.3A2.2 2.2 0 0 1 18.8 19.5H5.2A2.2 2.2 0 0 1 3 17.3V6.7A2.2 2.2 0 0 1 5.2 4.5Z", "M9 4.5v15"]);

export const PanelLeftClose = createIcon("PanelLeftClose", [
  "M5.2 4.5H18.8A2.2 2.2 0 0 1 21 6.7V17.3A2.2 2.2 0 0 1 18.8 19.5H5.2A2.2 2.2 0 0 1 3 17.3V6.7A2.2 2.2 0 0 1 5.2 4.5Z",
  "M9 4.5v15",
  "M16.2 9.5 13.7 12l2.5 2.5",
]);

export const PanelRight = createIcon("PanelRight", ["M5.2 4.5H18.8A2.2 2.2 0 0 1 21 6.7V17.3A2.2 2.2 0 0 1 18.8 19.5H5.2A2.2 2.2 0 0 1 3 17.3V6.7A2.2 2.2 0 0 1 5.2 4.5Z", "M15 4.5v15"]);

export const Pencil = createIcon("Pencil", ["M3.07 20.93L7.92 19.55L20.93 6.54L17.46 3.07L4.45 16.08Z", "M7.92 19.55L4.45 16.08"]);

export const PenLine = createIcon("PenLine", [
  "M7.65 17.55L11.58 16.66L20.35 7.89L17.31 4.85L8.54 13.62Z",
  "M11.58 16.66L8.54 13.62",
  "M11.5 20.5h9",
]);

export const Plus = createIcon("Plus", ["M12 4.5v15", "M4.5 12h15"]);

export const Printer = createIcon("Printer", [
  "M7 8V3.5h10V8",
  "M7 17H4.5A1.5 1.5 0 0 1 3 15.5v-6A1.5 1.5 0 0 1 4.5 8h15A1.5 1.5 0 0 1 21 9.5v6a1.5 1.5 0 0 1-1.5 1.5H17",
  "M8 13.5H16A1 1 0 0 1 17 14.5V19.5A1 1 0 0 1 16 20.5H8A1 1 0 0 1 7 19.5V14.5A1 1 0 0 1 8 13.5Z",
  "M17.2 10.8h.01",
]);

export const Redo2 = createIcon("Redo2", ["M15.5 4l5 5-5 5", "M20.5 9H9a5.5 5.5 0 0 0 0 11h4"]);

export const RefreshCw = createIcon("RefreshCw", [
  "M3.79 14.2A8.5 8.5 0 0 1 19.7 8.41",
  "M14.7 8.41H19.7V3.41",
  "M20.21 9.8A8.5 8.5 0 0 1 4.3 15.59",
  "M9.3 15.59H4.3V20.59",
]);

export const Replace = createIcon("Replace", [
  "M20.5 7.5H3.5",
  "M7.5 3.5l-4 4 4 4",
  "M3.5 16.5h17",
  "M16.5 12.5l4 4-4 4",
]);

export const Save = createIcon("Save", [
  "M6 3.5h8.5L20.5 9v9.5a2 2 0 0 1-2 2H5.5a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2Z",
  "M7.5 3.5v5h9v-5",
  "M7.5 20.5v-5h9v5",
]);

export const Search = createIcon("Search", ["M3.75 11a7.25 7.25 0 1 0 14.5 0a7.25 7.25 0 1 0 -14.5 0Z", "M16.13 16.13 20.5 20.5"]);

export const Settings2 = createIcon("Settings2", [
  "M10.45 5.79L10.53 2.72L13.47 2.72L13.55 5.79A6.4 6.4 0 0 1 16.6 7.55L19.31 6.08L20.78 8.63L18.15 10.24A6.4 6.4 0 0 1 18.15 13.76L20.78 15.37L19.31 17.92L16.6 16.45A6.4 6.4 0 0 1 13.55 18.21L13.47 21.28L10.53 21.28L10.45 18.21A6.4 6.4 0 0 1 7.4 16.45L4.69 17.92L3.22 15.37L5.85 13.76A6.4 6.4 0 0 1 5.85 10.24L3.22 8.63L4.69 6.08L7.4 7.55A6.4 6.4 0 0 1 10.45 5.79Z",
  "M9.2 12a2.8 2.8 0 1 0 5.6 0a2.8 2.8 0 1 0 -5.6 0Z",
]);

export const Share = createIcon("Share", [
  "M12 14.5V3.5",
  "M7.5 8 12 3.5 16.5 8",
  "M20.5 12.5V17a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 17v-4.5",
]);

export const ShieldCheck = createIcon("ShieldCheck", ["M12 3l8.5 3v5.5c0 4.8-3.4 7.7-8.5 9.5-5.1-1.8-8.5-4.7-8.5-9.5V6L12 3Z", "M8.8 11.8 11.2 14.2 15.5 9.9"]);

export const Sparkles = createIcon("Sparkles", [
  "M14.1 2.6Q15.9 8 21.3 9.8Q15.9 11.6 14.1 17Q12.3 11.6 6.9 9.8Q12.3 8 14.1 2.6Z",
  "M6.2 13.8Q7.1 16.5 9.8 17.4Q7.1 18.3 6.2 21Q5.3 18.3 2.6 17.4Q5.3 16.5 6.2 13.8Z",
]);

export const Sun = createIcon("Sun", [
  "M7.9 12a4.1 4.1 0 1 0 8.2 0a4.1 4.1 0 1 0 -8.2 0Z",
  "M18.6 12L21 12 M16.67 16.67L18.36 18.36 M12 18.6L12 21 M7.33 16.67L5.64 18.36 M5.4 12L3 12 M7.33 7.33L5.64 5.64 M12 5.4L12 3 M16.67 7.33L18.36 5.64",
]);

export const Trash2 = createIcon("Trash2", [
  "M3.5 6.5h17",
  "M9 6.5V4.8A1.3 1.3 0 0 1 10.3 3.5h3.4A1.3 1.3 0 0 1 15 4.8v1.7",
  "M5 6.5V18a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V6.5",
  "M10 10.5v6",
  "M14 10.5v6",
]);

export const Undo2 = createIcon("Undo2", ["M8.5 4l-5 5 5 5", "M3.5 9H15a5.5 5.5 0 0 1 0 11h-4"]);

export const X = createIcon("X", ["M6 6l12 12", "M18 6 6 18"]);
