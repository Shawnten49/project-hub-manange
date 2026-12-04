export const state = {
  projects: [],
  summary: { total: 0, running: 0, starting: 0, stopped: 0 },
  search: "",
  actionInFlight: new Set(),
  refreshing: false,
  initialized: false,
  hasRenderedProjects: false,
  projectStructureSignature: ""
};
