import { FileUp } from "lucide-react";
import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { formatBytes } from "@/lib/format";
import { cn } from "@/lib/utils";

interface FileDropzoneProps {
  accept: string;
  maxBytes: number;
  hint: string;
  onFile: (file: File) => void;
  onError: (message: string) => void;
  disabled?: boolean;
  /** Lower-case extensions that are allowed, e.g. [".pdf"]. */
  extensions: string[];
}

export function FileDropzone({ accept, maxBytes, hint, onFile, onError, disabled, extensions }: FileDropzoneProps) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const take = (file: File | undefined) => {
    if (!file) return;
    const name = file.name.toLowerCase();
    if (!extensions.some((ext) => name.endsWith(ext))) return onError(`Unsupported file type. Allowed: ${extensions.join(", ")}`);
    if (file.size === 0) return onError("The selected file is empty.");
    if (file.size > maxBytes) return onError(`File is too large (${formatBytes(file.size)}). Maximum is ${formatBytes(maxBytes)}.`);
    onFile(file);
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (!disabled) take(e.dataTransfer.files[0]);
  };

  return (
    <div
      onDragOver={(e: DragEvent<HTMLDivElement>) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors",
        dragging ? "border-primary bg-emerald-50/60" : "border-sage-300 bg-sage-25",
        disabled && "opacity-60",
      )}
    >
      <span className="flex size-10 items-center justify-center rounded-full bg-card shadow-card">
        <FileUp className="size-5 text-primary" aria-hidden />
      </span>
      <p className="mt-3 text-sm font-medium">
        Drag a file here, or{" "}
        <button type="button" disabled={disabled} className="text-primary underline-offset-4 hover:underline" onClick={() => input.current?.click()}>
          browse
        </button>
      </p>
      <p className="mt-1 text-xs text-muted-foreground">{hint}</p>
      <input
        ref={input}
        type="file"
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-label="Choose file"
        onChange={(e: ChangeEvent<HTMLInputElement>) => {
          take(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
    </div>
  );
}
