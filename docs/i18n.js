/*!
 * KO/EN bilingual switch — dictionary overlay, zero network requests.
 *
 *   <script src="i18n.js" data-theme="light" data-slot=".topbar__inner" defer></script>
 *
 * Reads ?lang=en · writes <html lang="en" data-lang="en"> so hub-nav.js follows.
 * The KO/EN control sits in the page header (data-slot) and falls back to a fixed pill.
 * Dictionary keys are Korean strings exactly as rendered; values are the English edition.
 * Inline markup (<em>, <b>, <a>) is allowed in values.
 */
(function () {
  'use strict';

  var DICT = {
"01 — 코퍼스": "01 — Corpus",
"02 — 판정 풀": "02 — Judging pool",
"03 — 발굴 성능": "03 — Discovery performance",
"04 — 코더 간 신뢰도": "04 — Inter-coder reliability",
"05 — 민감도": "05 — Sensitivity",
"06 — 재현": "06 — Reproducibility",
"0을 포함함": "Includes zero",
"GitHub 저장소": "GitHub repository",
"NARA Catalog API v2 · 쿼리 3개": "NARA Catalog API v2 · 3 queries",
"NARA 발굴 재현 파이프라인": "NARA discovery reproducibility pipeline",
"README · 재현 절차": "README · reproduction steps",
"RRF 융합": "RRF fusion",
"RRF 융합 rrf(k=60) over lexical+embedding": "RRF fusion rrf(k=60) over lexical+embedding",
"RRF 융합 — 0.274 @k=10": "RRF fusion — 0.274 @k=10",
"Reproducibility dashboard · 기록 발굴 방법론": "Reproducibility dashboard · discovery methodology",
"Snakemake가 없는 폐쇄망에서는 같은 DAG를 직접 실행하는 대체 러너를 씁니다. 어느 쪽이든 결과는 고정 스냅샷과 대조되어 다르면 실패합니다.": "On an air-gapped machine without Snakemake, an alternative runner executes the same DAG. Either way the result is checked against a fixed snapshot and fails on any difference.",
"depth 50 · 방법 간 중복 80% · 코더 1인 약 95분": "depth 50 · 80% overlap between methods · about 95 min per coder",
"embedding − lexical (nDCG) · 95% 구간 [-0.069, 0.170] · 양수 비율 0.703": "embedding − lexical (nDCG) · 95% interval [-0.069, 0.170] · positive share 0.703",
"k 선택": "Choose k",
"k에 따른 방법별 회수율 곡선": "Recall curve by method and k",
"nDCG@k · 점 = 점추정, 띠 = 95% 구간": "nDCG@k · dot = point estimate, band = 95% interval",
"© 2026 송창기 · 국가기록원 기록관리교육센터": "© 2026 Changgi Song · Records Management Education Centre, National Archives of Korea",
"· Python 3.12.16 · numpy 2.5.4 · pandas 3.1.2 · 통계 키 96개. 같은 설정·같은 시드면 같은 값이 나오고, 다르면 verify_repro 가 실패합니다.": "· Python 3.12.16 · numpy 2.5.4 · pandas 3.1.2 · 96 statistics keys. The same config and the same seed give the same values; anything else and verify_repro fails.",
"κ 하나로 말하지 않는다": "κ alone does not settle it",
"−0건 (제목 4자 미만)": "−0 items (titles under 4 characters)",
"−164건 (식별자 중복)": "−164 items (duplicate identifiers)",
"−8건 (자카드 ≥ 0.92)": "−8 items (Jaccard ≥ 0.92)",
"값": "value",
"같은 정합성 불변식을 검사합니다.": "It checks the same consistency invariants.",
"거친": "rough",
"건": "items",
"검수 — 품질 하네스": "Review — quality harness",
"결론 흔들림": "Conclusion shifts",
"관련 문서가 희소한 발굴 과제에서는 유병률 역설로 Cohen κ가 실제 일치도보다 낮게 나옵니다. 그래서 일치율·κ·Krippendorff α·Gwet AC1을 함께 제시하고, 차이가 나면 그 이유를 씁니다.": "In discovery tasks where relevant documents are scarce, the prevalence paradox pulls Cohen's κ below the true agreement. So we report raw agreement, κ, Krippendorff's α and Gwet's AC1 together, and explain any gap between them.",
"구간이 점추정을 감싸는가": "Does the interval cover the point estimate",
"구간입니다(재표집 단위: query). 구간이 0을 포함하는 것은 '차이 없음'이 아니라 '이 표본으로 방향을 정할 수 없음'입니다.": "interval (resampling unit: query). An interval that includes zero means this sample cannot settle the direction, not that there is no difference.",
"규칙별 우세 방법이 바뀌는지 확인": "Check whether the leading method changes with each rule",
"규칙에 따라 우세 방법이 달라집니다 — 그 사실을 결과로 보고합니다.": "The leading method changes with the rule — and that fact is reported as a result.",
"근사 중복 제거": "Near-duplicates removed",
"단순 일치율": "Raw agreement",
"대응 비교 · nDCG 차이": "Paired comparison · nDCG difference",
"대조 — 고정 스냅샷과 비교": "Check — compared against the fixed snapshot",
"데이터: NARA Catalog API v2 (공개 메타데이터)": "Data: NARA Catalog API v2 (public metadata)",
"두 코더 독립 판정": "Two coders judged independently",
"라이선스: MIT · 인용": "Licence: MIT · cite",
"모드": "Mode",
"무엇을 정답으로 삼았는가": "What counts as correct",
"민감도 분석 원자료 (tab03)": "Sensitivity analysis source data (tab03)",
"바로가기": "Skip to content",
"방법": "Method",
"방법별 nDCG와 신뢰구간": "nDCG and confidence interval by method",
"버전:": "Version:",
"변수": "Variable",
"복사": "Copy",
"본문으로 건너뛰기": "Skip to content",
"분석 대상": "Analysed",
"분석 대상 391-393건 · 임계값 0.86, 0.92, 0.95": "Analysed 391–393 items · thresholds 0.86, 0.92, 0.95",
"불일치 17건은 평가 제외 · 관련 24": "17 disagreements excluded · 24 relevant",
"생성": "Generated",
"생성 2026-12-07 23:09 UTC · 시드 20260729 · 설정": "Generated 2026-12-07 23:09 UTC · seed 20260729 · config",
"선별 흐름": "Screening flow",
"설정 해시": "Config hash",
"세 줄이면 같은 숫자가 나온다": "Three lines regenerate the same numbers",
"수집": "Collected",
"수집 대비 잔존 69.5%": "69.5% of collected items retained",
"수집부터 코더 간 신뢰도까지, 모든 정량 수치는": "Every metric, from collection to inter-coder reliability, comes from",
"수집에서 분석 대상까지": "From collection to analysis set",
"수치 불일치·키 누락과 함께": "together with number mismatches and missing keys",
"수치는 파이프라인 산출물에서만 읽습니다 · 손으로 입력한 값 0개": "All numbers are read from pipeline outputs · zero hand-typed values",
"숫자를 손으로 쓰지 않는 논문": "A paper whose numbers are never typed by hand",
"스킬 문서": "Skill document",
"시드": "Seed",
"식별자 완전 중복과 제목 3-gram 자카드 근사 중복을 걷어냅니다. 제거는 빠짐없이, 남기는 판단은 설정 파일에서만 합니다. 남은 비율이 곧 재현 가능한 분석 범위입니다.": "Duplicate identifiers and near-duplicates by title 3-gram Jaccard are removed. Every removal is logged; what is kept is decided only in the config file. The share that survives is exactly the reproducible analysis set.",
"실행 — 파이프라인 한 번": "Run — the pipeline once",
"실행 출처": "Run provenance",
"실행 출처.": "the run provenance.",
"어휘": "Lexical",
"어휘 (TF-IDF)": "Lexical (TF-IDF)",
"어휘 (TF-IDF) tfidf": "Lexical (TF-IDF) tfidf",
"어휘 (TF-IDF) — 0.307 @k=10": "Lexical (TF-IDF) — 0.307 @k=10",
"어휘 기반(TF-IDF)을 베이스라인으로, 의미 기반(임베딩)을 제안 방법으로 두고, 두 순위를 합친 RRF를 세 번째로 함께 봅니다. 신뢰구간은 쿼리 단위 재표집입니다.": "Lexical retrieval (TF-IDF) is the baseline, semantic retrieval (embeddings) is the proposed method, and a fusion of both rankings (RRF) is the third. Confidence intervals resample by query.",
"에 남깁니다.": ".",
"연계 논문 v20": "Companion paper v20",
"오프라인 fixture로 전체 DAG를 돌리고, 실행 증거를": "The whole DAG runs on offline fixtures, and the evidence lands in",
"완전 164 · 근사 8": "exact 164 · near 8",
"완전 중복 제거": "Exact duplicates removed",
"원고 (Quarto)": "Manuscript (Quarto)",
"을 경유합니다.": ".",
"이 표본으로는 두 방법의 우열을 정할 수 없습니다. 쿼리를 늘리거나 판정을 늘려야 합니다.": "This sample cannot rank the two methods. Add queries or add judgements.",
"임계값": "Threshold",
"임계값 민감도": "Threshold sensitivity",
"임베딩": "Embedding",
"임베딩 hashing-svd128": "Embedding hashing-svd128",
"임베딩 — 0.274 @k=10": "Embedding — 0.274 @k=10",
"임의 선택이 결론을 바꾸는가": "Do arbitrary choices move the conclusion",
"재현 절차": "Reproduction steps",
"저장소 열기": "Open repository",
"정답 / 관련": "Correct / relevant",
"정답 규칙": "Correctness rule",
"정답 규칙 agreement, coder_a, coder_b, union": "Correctness rule agreement, coder_a, coder_b, union",
"정답 채택": "Accepted as correct",
"제거 합계 172건 — 제거 사유는 clean_report.json 에 건별로 남습니다. 수치 합이 맞지 않으면 verify_repro 의 corpus_balance 불변식이 실패합니다.": "172 items removed — every removal and its reason is recorded per item in clean_report.json. If the numbers do not add up, the corpus_balance invariant in verify_repro fails.",
"제목 문자 3-gram 자카드": "Title character 3-gram Jaccard",
"중복 임계값과 정답 구성 규칙은 정당화가 필요한 선택입니다. 값을 흔들어 결론이 서는지 확인하고, 흔들리면 그 사실 자체를 결과로 보고합니다.": "The duplicate threshold and the rule for building the ground truth are choices that need justification. We perturb them to see whether the conclusion holds, and when it does not, we report that as a result.",
"중복 제거": "Duplicates removed",
"지표": "Metric",
"짧은 제목 제외": "Short titles excluded",
"출처 · 라이선스": "Source · licence",
"커밋": "Commit",
"쿼리": "Queries",
"쿼리 3개로 계산한": "computed from three queries, a",
"쿼리별 Cohen κ · 쿼리 수가 적으면 구간 대신 이 표를 봅니다": "Cohen's κ per query · with few queries, read this table instead of an interval",
"쿼리별 nDCG (점추정)": "nDCG per query (point estimate)",
"파이프라인 산출물 연결됨": "Pipeline outputs connected",
"판정": "Judged",
"판정 건수": "Judgements",
"판정 단위": "Judging unit",
"판정 풀": "Judging pool",
"판정은 depth-k 풀링으로 합니다. 각 방법의 상위 k건 합집합만 판정하므로, 어떤 방법도 풀 밖 문서로 평가에서 이득을 볼 수 없습니다. 두 코더가 합치한 건만 정답으로 채택하고 불일치 건수는 숨기지 않습니다.": "Judging uses depth-k pooling: only the union of each method's top k is judged, so no method can gain from documents outside the pool. Only items both coders agree on count as correct, and disagreements are never hidden.",
"한 곳에서 원고와 이 화면으로 흘러갑니다. 데이터가 바뀌면 문장이 아니라 파이프라인을 다시 돌립니다.": "one place, from which the manuscript and this screen both draw. When the data changes, we rerun the pipeline, not the sentences.",
"해외 소장 한국 기록 발굴 방법론의 정량 지표를 단일 명령으로 재생성하는 연구 소프트웨어. 원고의 모든 수치는": "Research software that regenerates every quantitative metric of a method for discovering Korean records held abroad from a single command. Every number in the manuscript passes through",
"화면 수치:": "Screen figures:",
"환경·산출물·스키마·재현성·원고 정합·페이지·테스트 7개 게이트를 통과해야 배포합니다.": "Seven gates — environment, outputs, schema, reproducibility, manuscript match, page and tests — must pass before release.",
"회수율 곡선 · R@K": "Recall curve · R@K",
"회수율 곡선 · R@k": "Recall curve · R@k",
"회수율은 판정 풀 내부에서 정의된 값입니다. 미판정 레코드는 비관련이 아니라 판정되지 않은 것이므로 전체 컬렉션 회수율로 확대 해석하지 않습니다.": "Recall is defined inside the judging pool. Unjudged records are unjudged, not irrelevant, so the figure is not a recall over the whole collection.",
"회수율의 범위.": "The scope of recall."
};
  var RULES = [["(\\d[\\d,]*)건\\s*\\(제목 (\\d+)자 미만\\)", "g", "$1 items (titles under $2 characters)"], ["(\\d[\\d,]*)건", "g", "$1 items"], ["(\\d[\\d,]*)개", "g", "$1"], ["제목 (\\d+)자 미만", "g", "titles under $1 characters"], ["쿼리 (\\d+)개", "g", "$1 queries"], ["임계값 ([\\d., ]+)", "g", "threshold $1"], ["자카드", "g", "Jaccard"], ["불일치 (\\d[\\d,]*)건은 평가 제외", "g", "$1 disagreements excluded from evaluation"], ["불일치 (\\d[\\d,]*)건", "g", "$1 disagreements"], ["정답 (\\d[\\d,]*)", "g", "relevant $1"], ["관련 (\\d[\\d,]*)", "g", "relevant $1"], ["양수 비율 ([\\d.]+)", "g", "positive share $1"], ["분석 대상 ([\\d\\-]+)건", "g", "analysed $1 items"], ["코더 1인 약 (\\d+)분", "g", "about $1 min per coder"], ["방법 간 중복 (\\d+)%", "g", "$1% overlap between methods"], ["명령", "g", "command"]];
  var TITLE_EN = "NARA discovery reproducibility pipeline — metrics dashboard";
  var META_EN = {"description": "A research pipeline that regenerates every quantitative metric of the NARA Korean-records discovery study from one command: corpus cleaning, depth-k judging pool, nDCG and recall, inter-coder reliability and sensitivity."};
  var SITE_CSS = "";

  var KO = /[\uac00-\ud7af]/;
  var KO_G = /[\uac00-\ud7af]/g;
  var script = document.currentScript || document.querySelector('script[src*="i18n.js"]');
  var ds = (script && script.dataset) || {};
  var theme = ds.theme || 'light';
  var slotSel = ds.slot || '';
  /* parts the site fills itself (chat messages, live output) are never rewritten */
  var SKIP_SEL = ds.skip || '';
  function skipped(el) {
    if (!SKIP_SEL || !el || !el.closest) return false;
    try { return !!el.closest(SKIP_SEL); } catch (e) { return false; }
  }

  var params;
  try { params = new URLSearchParams(location.search); } catch (e) { params = null; }

  /* Which language this visit uses — ① ?lang=ko|en  ② this site's saved choice
     ③ timezone / browser language (Asia/Seoul or ko-* → Korean, anywhere else → English). */
  var LSKEY = ds.ls || 'ls-lang';
  function store(v) { try { localStorage.setItem(LSKEY, v); } catch (e) {} }
  function saved() { try { return localStorage.getItem(LSKEY); } catch (e) { return null; } }
  function autoLang() {
    try {
      var tz = '';
      try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
      var nl = String(navigator.language || (navigator.languages && navigator.languages[0]) || '').toLowerCase();
      return (tz === 'Asia/Seoul' || nl.indexOf('ko') === 0) ? 'ko' : 'en';
    } catch (e) { return 'ko'; }
  }
  function resolveLang() {
    var q = params ? String(params.get('lang') || '').toLowerCase() : '';
    if (q === 'en' || q === 'ko') { store(q); return q; }
    var s = saved();
    if (s === 'en' || s === 'ko') return s;
    return autoLang();
  }
  var LANG = resolveLang();
  var isEN = LANG === 'en';

  function norm(s) { return String(s == null ? '' : s).replace(/\s+/g, ' ').trim(); }

  function lookup(s) {
    var k = norm(s);
    if (!k || !KO.test(k)) return null;
    return Object.prototype.hasOwnProperty.call(DICT, k) ? DICT[k] : null;
  }

  /* Dynamic strings (counts, dates, numbers) — an ordered rule list per site. */
  /* 억원 → KRW with a readable magnitude (437억원 → KRW 43.7bn, 74,000억원 → KRW 7.4tn). */
  function eok(n) {
    if (!isFinite(n)) return null;
    var v, u;
    if (n >= 10000) { v = n / 10000; u = 'tn'; }
    else if (n >= 10) { v = n / 10; u = 'bn'; }
    else { v = n * 100; u = 'm'; }
    var d = v >= 100 ? 0 : 1;
    return 'KRW ' + v.toFixed(d).replace(/\.0$/, '') + u;
  }

  function ruleify(s) {
    if (!KO.test(s)) return null;
    var out = s;
    for (var i = 0; i < RULES.length; i++) {
      var r = RULES[i], fmt = r[3] || '';
      try {
        if (fmt === 'eok') {
          out = out.replace(new RegExp(r[0], r[1] || 'g'), function (m, g1) {
            var t = eok(parseFloat(String(g1).replace(/,/g, '')));
            return t == null ? m : t;
          });
        } else {
          out = out.replace(new RegExp(r[0], r[1] || 'g'), r[2]);
        }
      } catch (e) { /* noop */ }
    }
    /* Accept a partial rule pass when most of the Korean is gone — the echo of a
       user's own query (?q=진료기록부) legitimately stays in Korean. */
    if (out === s) return null;
    var before = (s.match(KO_G) || []).length, after = (out.match(KO_G) || []).length;
    return !after || after <= before * 0.4 ? out : null;
  }

  var ATTRS = ['placeholder', 'aria-label', 'title', 'alt', 'aria-description'];

  function applyAttrs(root) {
    var els = root.querySelectorAll('[placeholder],[aria-label],[title],[alt],[aria-description]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (skipped(el)) continue;
      for (var j = 0; j < ATTRS.length; j++) {
        var a = ATTRS[j], v = el.getAttribute(a);
        if (!v || !KO.test(v)) continue;
        var t = lookup(v) || ruleify(v);
        if (t != null) el.setAttribute(a, t);
      }
    }
  }

  /* A text node inside <pre>/<code> can hold several lines; translate line by line so the
     terminal layout and its indentation survive. */
  function applyLines(n) {
    var raw = n.nodeValue;
    if (raw.indexOf('\n') < 0) return null;
    var lines = raw.split('\n'), hit = false;
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].match(/^(\s*)([\s\S]*?)(\s*)$/);
      if (!m || !KO.test(m[2])) continue;
      var t = lookup(m[2]) || ruleify(m[2]);
      if (t != null) { lines[i] = m[1] + t + m[3]; hit = true; }
    }
    return hit ? lines.join('\n') : null;
  }

  function applyTextNodes(root) {
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var jobs = [], n, t, r;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue || !KO.test(n.nodeValue)) continue;
      if (skipped(n.parentElement)) continue;
      t = lookup(n.nodeValue);
      if (t != null) { jobs.push([n, t, 1]); continue; }
      var pl = applyLines(n);
      if (pl != null) { jobs.push([n, pl, 0]); continue; }
      r = ruleify(n.nodeValue);
      if (r != null) jobs.push([n, r, 0]);
    }
    for (var i = 0; i < jobs.length; i++) {
      if (!jobs[i][2]) { jobs[i][0].nodeValue = jobs[i][1]; continue; }
      var raw = jobs[i][0].nodeValue;
      var lead = (raw.match(/^\s*/) || [''])[0];
      var trail = (raw.match(/\s*$/) || [''])[0];
      jobs[i][0].nodeValue = lead + jobs[i][1] + trail;
    }
  }

  /* Block pass: a sentence split by inline markup (<b>, <br>, <em>) is matched whole.
     Interactive or media descendants are never replaced unless the EN edition carries
     its own <a> markup, so links, buttons, images and players keep working. */
  var BLOCK_SEL = 'h1,h2,h3,h4,h5,h6,p,li,td,th,summary,figcaption,dt,dd,blockquote,caption,label,div,strong,em,b,small';
  var GUARD = 'a,button,input,select,textarea,img,svg,video,iframe,audio,[role="button"],[onclick]';
  /* never rewrite a container the site renders into (charts, tables, id'd nodes):
     replacing its innerHTML destroys the nodes its own script still holds. */
  var KEEP = 'canvas,svg,[id],table,ul,ol,pre,code';

  function applyBlocks(root) {
    var els = root.querySelectorAll(BLOCK_SEL);
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (!el.children.length) continue;
      if (skipped(el)) continue;
      if (!KO.test(el.textContent)) continue;
      var t = lookup(el.innerText) || lookup(el.textContent);
      if (t == null) continue;
      if (el.querySelector(KEEP)) continue;
      if (el.querySelector(GUARD) && t.indexOf('<a ') === -1 && t.indexOf('<button') === -1) continue;
      el.innerHTML = t;
    }
  }

  function setMeta() {
    if (!isEN) return;
    if (TITLE_EN && document.title !== TITLE_EN) document.title = TITLE_EN;
    for (var k in META_EN) {
      if (!Object.prototype.hasOwnProperty.call(META_EN, k)) continue;
      var el = document.querySelector('meta[name="' + k + '"],meta[property="' + k + '"]');
      if (el) el.setAttribute('content', META_EN[k]);
    }
  }

  function applyAll() {
    applyBlocks(document.body);
    applyTextNodes(document.body);
    applyAttrs(document.body);
    setMeta();
    document.documentElement.lang = 'en';
    document.documentElement.setAttribute('data-lang', 'en');
  }

  /* ── KO/EN control — header slot, fixed pill as fallback ─────────────────── */
  var CSS = '' +
    '.ls{--ls-line:rgba(127,127,127,.42);--ls-hover:rgba(127,127,127,.14);--ls-on:rgba(127,127,127,.20);' +
    '--ls-ink:#0f172a;color:var(--ls-ink);' +
    'display:inline-flex;align-items:center;gap:0;flex:0 0 auto;padding:2px;border:1px solid var(--ls-line);' +
    'border-radius:999px;font:800 12px/1 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;' +
    'letter-spacing:.04em;vertical-align:middle}' +
    '.ls[data-ink="light"]{--ls-ink:#f5f7fa;--ls-line:rgba(255,255,255,.30);--ls-hover:rgba(255,255,255,.12);--ls-on:rgba(255,255,255,.18)}' +
    '.ls a{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;padding:0 10px;' +
    'border-radius:999px;color:var(--ls-ink);text-decoration:none;transition:background-color .18s,color .18s}' +
    '.ls a:hover{background:var(--ls-hover)}' +
    '.ls a:focus-visible{outline:2px solid currentColor;outline-offset:2px}' +
    '.ls a[aria-current="true"]{background:var(--ls-on);text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:2px}' +
    '.ls-sep{width:1px;height:14px;background:var(--ls-line)}' +
    '.ls .ls-d{display:contents}' +
    '.ls .ls-m{display:none}' +
    '@media (max-width:640px){.ls .ls-d{display:none}.ls .ls-m{display:inline-flex}}' +
    '#ls-fixed{position:fixed;left:12px;bottom:calc(12px + env(safe-area-inset-bottom));z-index:2147483000;' +
    'background:rgba(18,22,30,.86);color:#f8fafc;--ls-ink:#f8fafc;--ls-line:rgba(255,255,255,.32);' +
    '--ls-hover:rgba(255,255,255,.14);--ls-on:rgba(255,255,255,.22);' +
    '-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);box-shadow:0 6px 22px rgba(0,0,0,.28)}' +
    '#ls-fixed[data-inv="1"]{background:rgba(255,255,255,.92);color:#0f172a;--ls-ink:#0f172a;' +
    '--ls-line:rgba(15,23,42,.18);--ls-hover:rgba(15,23,42,.06);--ls-on:rgba(15,23,42,.12)}' +
    '@media print{.ls,#ls-fixed{display:none}}';

  function hrefFor(lang) {
    var u;
    try { u = new URL(location.href); } catch (e) { return '?lang=' + lang; }
    u.searchParams.set('lang', lang);
    return u.pathname + (u.search || '') + u.hash;
  }

  function esc(s) { return String(s).replace(/"/g, '%22').replace(/</g, '%3C'); }

  function buildSwitch() {
    if (document.getElementById('ls-fixed') || document.querySelector('.ls')) return;
    var st = document.createElement('style');
    st.textContent = CSS + SITE_CSS;
    document.head.appendChild(st);

    var box = document.createElement('div');
    box.className = 'ls';
    box.setAttribute('data-ink', ds.ink || 'dark');
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', isEN ? 'Language' : 'Language / 언어');
    box.innerHTML =
      '<span class="ls-d">' +
      '<a href="' + esc(hrefFor('ko')) + '" lang="ko" hreflang="ko"' + (isEN ? '' : ' aria-current="true"') + '>KO</a>' +
      '<span class="ls-sep" aria-hidden="true"></span>' +
      '<a href="' + esc(hrefFor('en')) + '" lang="en" hreflang="en"' + (isEN ? ' aria-current="true"' : '') + '>EN</a>' +
      '</span>' +
      '<a class="ls-m" href="' + esc(hrefFor(isEN ? 'ko' : 'en')) + '" lang="' + (isEN ? 'ko' : 'en') + '"' +
      ' hreflang="' + (isEN ? 'ko' : 'en') + '" aria-label="' + (isEN ? 'View in Korean' : 'View in English') + '">' +
      (isEN ? 'KO' : 'EN') + '</a>';

    var host = null;
    if (slotSel) {
      try { host = document.querySelector(slotSel); } catch (e) { host = null; }
    }
    if (host) {
      host.appendChild(box);
    } else {
      box.id = 'ls-fixed';
      document.body.appendChild(box);
    }
    /* a click is the visitor's own choice — remember it (and keep the language in the URL) */
    Array.prototype.forEach.call(box.querySelectorAll('a'), function (a) {
      a.addEventListener('click', function () { store(a.getAttribute('hreflang') || (isEN ? 'ko' : 'en')); });
    });
  }

  function start() {
    if (isEN) applyAll();
    else document.documentElement.lang = 'ko';
    buildSwitch();
    if (!isEN) return;
    // dynamic content (React views, hub-nav, tab panels) — re-apply as it appears
    var pending = false;
    var obs = new MutationObserver(function () {
      if (pending) return;
      pending = true;
      setTimeout(function () { pending = false; applyAll(); }, 60);
    });
    obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  function boot() {
    var delay = Number(ds.delay || 0);
    if (ds.when === 'load') setTimeout(start, delay || 150);
    else start();
  }
  if (document.readyState === 'complete') boot();
  else if (ds.when === 'load') window.addEventListener('load', boot);
  else if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
