import React from "react";
import { cn } from "../utils/cn";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  helperText?: string;
  errorText?: string;
}

export function Input({
  id,
  label,
  helperText,
  errorText,
  className,
  ...props
}: InputProps) {
  const generatedId = React.useId();
  const inputId = id ?? generatedId;
  const helperId = helperText ? `${inputId}-helper` : undefined;
  const errorId = errorText ? `${inputId}-error` : undefined;
  const describedBy = [helperId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-ink-primary">
        {label}
      </label>
      <input
        id={inputId}
        aria-invalid={errorText ? true : undefined}
        aria-describedby={describedBy}
        className={cn(
          "min-h-[44px] w-full rounded-input border bg-surface px-3 text-base text-ink-primary placeholder:text-ink-secondary",
          errorText ? "border-status-danger" : "border-border-subtle",
          className
        )}
        {...props}
      />
      {helperText && !errorText && (
        <p id={helperId} className="text-xs text-ink-secondary">
          {helperText}
        </p>
      )}
      {errorText && (
        <p id={errorId} role="alert" className="text-xs font-medium text-status-danger">
          {errorText}
        </p>
      )}
    </div>
  );
}

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  options: SelectOption[];
  helperText?: string;
}

export function Select({
  id,
  label,
  options,
  helperText,
  className,
  ...props
}: SelectProps) {
  const generatedId = React.useId();
  const selectId = id ?? generatedId;
  const helperId = helperText ? `${selectId}-helper` : undefined;

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={selectId} className="text-sm font-medium text-ink-primary">
        {label}
      </label>
      <select
        id={selectId}
        aria-describedby={helperId}
        className={cn(
          "min-h-[44px] w-full rounded-input border border-border-subtle bg-surface px-3 text-base text-ink-primary",
          className
        )}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {helperText && (
        <p id={helperId} className="text-xs text-ink-secondary">
          {helperText}
        </p>
      )}
    </div>
  );
}
