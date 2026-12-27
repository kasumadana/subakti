export function Wordmark() {
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 9,
        color: "var(--text)",
        fontFamily: "var(--sans)",
        fontSize: 16,
        fontWeight: 650,
        letterSpacing: "-0.025em",
        lineHeight: 1,
        whiteSpace: "nowrap",
      }}
    >
      <svg
        aria-hidden="true"
        width="24"
        height="24"
        viewBox="0 0 256 256"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <rect x="16" y="16" width="224" height="224" rx="52" fill="#0c6b78" />
        <path
          fill="#ffffff"
          d="M190 52 H96 A46 46 0 0 0 96 144 H100 A16 16 0 0 0 100 112 H96 A14 14 0 0 1 96 84 H190 A16 16 0 0 0 190 52 Z"
        />
        <path
          fill="#7ee6d8"
          d="M66 204 H160 A46 46 0 0 0 160 112 H156 A16 16 0 0 0 156 144 H160 A14 14 0 0 1 160 172 H66 A16 16 0 0 0 66 204 Z"
        />
      </svg>
      <span>Subakti</span>
    </span>
  );
}
