import React from "react";

export function TenderLensMark({ className = "h-8 w-8" }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <rect width="64" height="64" rx="16" fill="#0F172A" />
      <rect x="2" y="2" width="60" height="60" rx="14" stroke="#1E293B" strokeWidth="2" />
      <circle cx="32" cy="32" r="20" stroke="#14B8A6" strokeWidth="3" />
      <path
        d="M32 12C38 18 40 24 32 32C40 30 46 32 52 32C46 38 40 40 32 32C34 40 32 46 32 52C26 46 24 40 32 32C24 34 18 32 12 32C18 26 24 24 32 32C30 24 32 18 32 12Z"
        fill="#2DD4BF"
        fillOpacity="0.22"
        stroke="#2DD4BF"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <circle cx="32" cy="32" r="5" fill="#0F172A" stroke="#5EEAD4" strokeWidth="2.5" />
      <circle cx="32" cy="32" r="2" fill="#5EEAD4" />
    </svg>
  );
}
