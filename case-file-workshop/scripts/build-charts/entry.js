// excel-desk 대시보드가 쓰는 차트 묶음의 시작 파일.
// React, ztd-charts, 지도 세 장을 파일 하나로 묶어 window.ZtdDesk 로 내놓는다.
import { Component, createElement as h } from "react";
import { createRoot } from "react-dom/client";
import { Chart, ThemeProvider, registerMap } from "ztd-charts";
import { validateSpec, chartsIn, GROUPS, LEVELS } from "ztd-charts/spec";
import { world } from "ztd-charts/geo/world";
import { usStates } from "ztd-charts/geo/us-states";
import { krSido } from "ztd-charts/geo/kr-sido";

registerMap(world);
registerMap(usStates);
registerMap(krSido);

// 차트 하나가 그리다 실패해도 대시보드의 다른 패널은 남게 한다.
class Guard extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  componentDidUpdate(prev) {
    if (prev.stamp !== this.props.stamp && this.state.error) this.setState({ error: null });
  }
  render() {
    if (this.state.error) {
      return h("div", { className: "zerr", role: "alert" }, "이 차트를 그리지 못했습니다: " + (this.state.error.message || this.state.error));
    }
    return this.props.children;
  }
}

const roots = new WeakMap();

function mount(node, spec, opts) {
  opts = opts || {};
  let root = roots.get(node);
  if (!root) {
    root = createRoot(node);
    roots.set(node, root);
  }
  root.render(
    h(Guard, { stamp: opts.stamp },
      h(ThemeProvider, { theme: opts.theme || "light", base: opts.base, locale: opts.locale || "ko-KR" },
        h(Chart, { spec, onClick: opts.onClick }))));
}

function unmount(node) {
  const root = roots.get(node);
  if (root) {
    root.unmount();
    roots.delete(node);
  }
}

window.ZtdDesk = {
  version: __ZTD_VERSION__,
  mount,
  unmount,
  validate: (spec) => validateSpec(spec, { lang: "ko" }),
  charts: () => chartsIn("ko"),
  groups: GROUPS,
  levels: LEVELS,
};
