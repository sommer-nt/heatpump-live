// Minimaler Ersatz für die Home-Assistant-Elemente, die die Karten verwenden
customElements.define("ha-card", class extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML =
      "<style>:host{display:block;background:var(--card-background-color);border:1px solid var(--line);border-radius:16px;" +
      "box-shadow:var(--card-shadow,none);color:var(--primary-text-color)}</style><slot></slot>";
  }
});
customElements.define("ha-icon", class extends HTMLElement {
  connectedCallback() { this.style.display = "none"; }
});
window.customCards = window.customCards || [];
