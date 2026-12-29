// Home Assistant fills a single 24 × 24 path with the sidebar's theme color.
// Wind each inner square in reverse to keep the center transparent.
const tile = (x, y) =>
  `M${x} ${y}h4a2.25 2.25 0 0 1 2.25 2.25v4a2.25 2.25 0 0 1-2.25 2.25h-4a2.25 2.25 0 0 1-2.25-2.25v-4a2.25 2.25 0 0 1 2.25-2.25Z` +
  "m0 2a.25.25 0 0 0-.25.25v4a.25.25 0 0 0 .25.25h4a.25.25 0 0 0 .25-.25v-4a.25.25 0 0 0-.25-.25Z";

const check =
  "M13.151 18.649L15.951 21.449A1.2 1.2 0 0 0 17.743 21.342L22.543 15.242A1.2 1.2 0 0 0 20.657 13.758L16.693 18.796L14.849 16.951A1.2 1.2 0 0 0 13.151 18.649Z";
const path = tile(4.25, 2) + tile(15.75, 2) + tile(4.25, 13.5) + check;

const icons = (window.customIcons ??= {});
icons["matter-keeper"] ??= {
  getIcon: async (name) => ({ path: name === "keeper-check" ? path : "" }),
  getIconList: async () => [{ name: "keeper-check", keywords: ["matter", "keeper"] }],
};
