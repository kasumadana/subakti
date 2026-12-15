export function Wordmark() {
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 9,
        color: "var(--brand-hover)",
        fontSize: 26,
        fontWeight: 730,
        letterSpacing: "-1px",
        lineHeight: 1,
      }}
    >
      <svg
        aria-hidden="true"
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="none"
        strokeWidth="4.1"
        strokeLinecap="round"
      >
        <path
          d="M3 8c9 0 11 5 13 9s4 7 13 7M3 15c8 0 8 12 18 14M29 3c-7 0-9 4-12 8"
          stroke="var(--brand)"
        />
        <path d="M29 11c-4 0-5 2-7 4M3 23c3 0 4 3 6 5" stroke="#639472" />
      </svg>
      subakti
    </span>
  );
}
