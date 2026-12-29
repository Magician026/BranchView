'use strict';

// Explicit UI keys only. Conversation titles, messages, quotes and summaries
// never pass through this module.
const COPY = {
  turn: ['第', 'Turn'],
  turns: ['轮', 'turns'],
  messages: ['条消息', 'messages'],
  you: ['你', 'You'],
  inherited: ['继承自', 'Inherited from'],
  originalThread: ['原会话', 'the source thread'],
  branchStartsHere: ['本分支从这里开始', 'This branch starts here'],
  inProgress: ['回复中', 'In progress'],
  interrupted: ['已中断', 'Interrupted'],
  unfinished: ['未完成', 'Incomplete'],
  readFailed: ['读取失败，请刷新重试', 'Could not read. Refresh and try again.'],
  forked: ['轮分出', ' forked'],
  quoted: ['轮引用', ' quoted'],
  appOnly: ['请从「枝图」打开本机会话。', 'Open this conversation from the BranchView app.'],
  brand: ['枝图', 'BranchView'],
  refresh: ['重新读取 Codex', 'Refresh Codex'],
  searchPlaceholder: ['搜索标题、原话或项目', 'Search chats or projects'],
  searchLabel: ['搜索会话', 'Search conversations'],
  withBranches: ['有分支', 'With branches'],
  allThreads: ['全部会话', 'All conversations'],
  allProjects: ['全部项目', 'All projects'],
  filterProjects: ['筛选 Codex 项目', 'Filter Codex projects'],
  recent: ['最近更新', 'Recently updated'],
  mostBranches: ['分支最多', 'Most branches'],
  autoNaming: ['自动命名', 'Auto naming'],
  system: ['系统', 'System'],
  light: ['浅色', 'Light'],
  dark: ['深色', 'Dark'],
  language: ['界面语言', 'Interface language'],
  zh: ['中文', '中文'],
  en: ['English', 'English'],
  followSystem: ['跟随 macOS 外观', 'Follow macOS appearance'],
  toggleList: ['收起或展开主线列表', 'Toggle thread list'],
  fullConversation: ['完整对话', 'Full conversation'],
  recentBranch: ['最近分支', 'Recent branch'],
  openMain: ['打开主线', 'Open main thread'],
  branchOverview: ['分支全景', 'Branch overview'],
  loading: ['正在读取', 'Loading'],
  loadingCodex: ['正在读取 Codex', 'Loading Codex'],
  localOnly: ['只查看本机的分支和主线', 'Local threads and branches only'],
  panHint: ['拖动平移', 'Drag to pan'],
  cardHint: ['点卡片查看原话或新建分支', 'Click a card to inspect or fork'],
  zoomOut: ['缩小', 'Zoom out'],
  zoomIn: ['放大', 'Zoom in'],
  resetZoom: ['原始比例', 'Reset zoom'],
  fitTree: ['适应画布', 'Fit canvas'],
  toggleLayout: ['切换横向或纵向排列', 'Toggle layout'],
  transcript: ['完整对话', 'Full conversation'],
  loadingTranscript: ['正在读取本机记录…', 'Loading local transcript…'],
  refreshTranscript: ['刷新完整对话', 'Refresh transcript'],
  closeTranscript: ['关闭完整对话', 'Close transcript'],
  findContent: ['查找对话内容', 'Find in conversation'],
  findPlaceholder: ['在对话中查找', 'Find in conversation'],
  previous: ['上一个匹配', 'Previous match'],
  next: ['下一个匹配', 'Next match'],
  index: ['对话目录', 'Conversation index'],
  jumpTurn: ['跳到某一轮', 'Jump to a turn'],
  jumpFork: ['跳到分叉处', 'Jump to fork'],
  jumpEnd: ['跳到末尾', 'Jump to end'],
  selectText: [
    '选中消息中的一句话，即可从该轮新建分支。',
    'Select text in a message to fork from that turn.',
  ],
  quoteFork: ['引用并分支', 'Quote and fork'],
  createHere: ['从这里新建分支？', 'Create a branch here?'],
  cancel: ['取消', 'Cancel'],
  createOpen: ['创建并打开', 'Create and open'],
  quoteMessage: ['引用整条', 'Quote message'],
  main: ['主线', 'Main thread'],
  branch: ['分支', 'Branch'],
  branchDetails: ['分支详情', 'Branch details'],
  mainDetails: ['主线详情', 'Main thread details'],
  sourceThread: ['来源会话', 'Source thread'],
  forkPoint: ['分叉位置', 'Fork point'],
  firstBranch: ['分支里的第一句', 'First message in branch'],
  firstMain: ['主线里的第一句', 'First message in main thread'],
  latestQuestion: ['最近一次提问', 'Latest question'],
  showQuote: ['展开完整原话', 'Show full quote'],
  hideQuote: ['收起原话', 'Collapse quote'],
  openCodex: ['在 Codex 打开', 'Open in Codex'],
  newBranch: ['新建分支', 'New branch'],
  restoreQuestion: ['恢复原名？', 'Restore original title?'],
  restoreKeep: ['恢复并保留', 'Restore and keep'],
  close: ['关闭', 'Close'],
  summarizing: ['正在概括', 'Summarizing'],
  waiting: ['等待新内容', 'Waiting for new content'],
  failed: ['暂未改名', 'Not renamed'],
  default: ['待命名', 'Waiting to name'],
  kept: ['保留原名', 'Original title kept'],
  restored: ['已恢复原名', 'Original title restored'],
  emptyTranscript: ['本机暂时没有可读取的对话正文。', 'No local transcript is available.'],
  noBranches: ['还没有分支', 'No branches yet'],
  noThreads: ['还没有本机会话', 'No local conversations'],
  unassigned: ['未归入项目', 'Unassigned'],
  unknownDate: ['未知日期', 'Unknown date'],
  today: ['今天', 'Today'],
  yesterday: ['昨天', 'Yesterday'],
  updated: ['更新', 'Updated'],
  from: ['来自', 'From'],
  shared: ['共享原话', 'Shared source message'],
  autoUpdate: ['直接更新 Codex 分支名', 'Update Codex branch titles directly'],
  localModelSummary: [
    '用本机模型概括新内容，标题采用「主题 · 动作」',
    'Summarize new content locally with “topic · action” titles',
  ],
  keepGenerated: [
    '只改创建时自动编号、此后没有改过名的分支。',
    'Only branches that kept Codex’s generated numbered title are changed.',
  ],
  namingContinues: [
    '关闭窗口后继续运行，退出枝图后暂停。',
    'Naming continues after the window closes and stops when you quit BranchView.',
  ],
  manualKept: ['手动标题和来源不确定的标题都会保留。', 'Manual titles and uncertain titles are kept.'],
  noNewQuestion: ['分支还没有新的提问。', 'This branch has no new question yet.'],
  created: ['分支已创建。', 'Branch created.'],
  createdOpening: ['已新建分支，正在打开 Codex。', 'Branch created. Opening Codex.'],
  currentReply: ['等待当前回复结束', 'Wait for the current reply to finish'],
  archived: ['已归档，请先在 Codex 取消归档', 'Archived. Restore it in Codex first'],
  createDescription: [
    '从这条会话的末尾继续，保留已有上下文。新分支将在 Codex 中打开，等你发送第一条消息。',
    'Continue from the end of this conversation with its context. The new branch opens in Codex and waits for your first message.',
  ],
  provider: ['提供方', 'Provider'],
  model: ['模型', 'Model'],
  chooseModel: ['请选择本机模型', 'Choose a local model'],
  loadingModels: ['读取本机模型…', 'Loading local models…'],
  noModels: ['暂未找到模型', 'No local models found'],
  summaryLanguage: ['命名语言', 'Title language'],
  autoLanguage: ['跟随对话语言', 'Follow conversation language'],
  simplifiedChinese: ['简体中文', 'Simplified Chinese'],
  demoNote: ['演示模式不会连接本机模型。', 'Demo mode never connects to a local model.'],
  localOnlyModel: [
    '摘录仅发往本机服务。请选择在本机运行的模型。',
    'Excerpts go to this Mac only. Choose a model that runs locally.',
  ],
  namingHistory: ['命名记录', 'Naming history'],
  updatedCount: ['已更新', 'updated'],
  original: ['原名', 'Original'],
  retry: ['重试', 'Retry'],
  restoreOriginal: ['恢复原名', 'Restore original title'],
  emptyHistory: [
    '发现能确认的默认分支名后，记录会出现在这里。',
    'Confirmed default titles will appear here.',
  ],
};
COPY.endpoint = ['地址', 'Endpoint'];
Object.assign(COPY, {
  branchCount: ['分支数', 'Branches'],
  agentSource: ['从此子任务创建了独立会话。', 'Independent thread created by this subtask.'],
  noQuestion: ['暂无提问记录', 'No question recorded'],
  missingRoot: ['本机未找到原主线记录', 'Original thread not found locally'],
  noSharedQuote: ['未找到共享的原话', 'No shared quote found'],
  archivedStatus: ['已归档', 'Archived'],
  sourceLabel: ['来源会话', 'Source thread'],
  mainLabel: ['主线', 'Main thread'],
  expandQuote: ['展开完整原话', 'Show full quote'],
  collapseQuote: ['收起原话', 'Collapse quote'],
  copyCitation: ['复制引用', 'Copy citation'],
  copied: ['已复制引用。', 'Citation copied.'],
  copyFailed: ['未能复制，请直接选择原文。', 'Could not copy. Select the original text directly.'],
  restoreConfirm: ['Codex 中的标题将恢复为「', 'Restore the original Codex title “'],
  restoreConfirmEnd: ['」，以后会保留这个名称。', '” and exclude this branch from future renaming?'],
  restoredToast: ['已恢复原名', 'Original title restored'],
  paused: ['已暂停', 'Paused'],
  summarizingActivity: ['正在概括', 'Summarizing'],
  enabledActivity: ['已开启', 'Enabled'],
  pendingActivity: ['个待处理', 'pending'],
});
Object.assign(COPY, { closeDetail: ['关闭详情', 'Close details'] });
Object.assign(COPY, {
  saveSettings: ['保存设置', 'Save settings'],
  settingsSaved: ['设置已保存', 'Settings saved'],
  refreshModels: ['刷新模型', 'Refresh models'],
  modelRequired: ['请先选一个已安装的模型。', 'Choose an installed model first.'],
  previewReady: ['已预览分支，刷新可重置。', 'Fork preview ready. Reload to reset.'],
  openFailed: [
    '分支已创建。可在详情中复制引用，再打开 Codex。',
    'Branch created. Copy the quote in Details and open Codex again.',
  ],
  missingIndex: ['正在等待 Codex 的本机记录。', 'Waiting for the local Codex index.'],
});
// Only service-generated messages go through this table.
const serviceCopy = {
  "枝图已在另一个窗口运行。": "BranchView is already running in another window.",
  "原会话标题已经变化，未覆盖。": "The title has changed. It was left untouched.",
  "请重新选择原话。": "Select the quote again.",
  "请在同一条消息内选择 1 到 2000 个字。": "Select 1–2,000 characters within one message.",
  "原话或轮次已变化，请刷新完整对话后重新选择。": "The message or turn has changed. Refresh the conversation and select it again.",
  "无法确认这轮对话已经结束，请选择其他轮次。": "This turn could not be verified. Choose another completed turn.",
  "会话已归档或不在本机，无法新建分支。": "This chat is archived or unavailable on this Mac.",
  "这条会话还在运行，等回复结束后再分叉。": "Wait for the current reply to finish before forking.",
  "Codex 未确认创建结果。请先刷新会话列表，避免重复创建。": "Codex did not confirm the fork. Refresh the list before trying again.",
  "未能确认新分支，请先刷新会话列表。": "Could not verify the new branch. Refresh your chats first.",
  "编号记录不完整，暂时保留标题。": "The title was kept because its history is incomplete.",
  "本机索引暂未同步，请稍后刷新。": "The local index is still syncing. Refresh in a moment.",
  "未能打开 Codex，请在新分支详情中再次打开。": "Could not open Codex. Try again from the new branch details.",
  "找不到会话，请刷新后再试。": "Chat not found. Refresh and try again.",
  "请选择要引用的原话。": "Select the text you want to quote.",
  "操作已失效，请刷新后再试。": "This action has expired. Refresh and try again.",
  "检测到标题已在 Codex 中变化，未覆盖。": "The title changed in Codex and was left untouched.",
  "操作未确认，请刷新后核对。": "Could not confirm the operation. Refresh and check the result.",
  "分支已创建，但来源暂未核对，请刷新后核查。": "Refresh to verify the source of the new branch.",
  "分支已创建，但标题未确认，请刷新后核查。": "Refresh to verify the new branch title.",
  "分支已创建，但项目归属未确认，请刷新后核查。": "Refresh to verify the project assigned to the new branch.",
  "分支已创建，Codex 已有自定义标题，已保留原标题。": "The custom title in Codex was preserved.",
  "分支已创建，但项目归属与源会话不同，已保留 Codex 的归属。": "The new branch kept the different project assigned by Codex."
};
const i18n = {
  mode: 'system',
  language: 'zh',
  resolve(mode = 'system') {
    this.mode = ['system', 'zh', 'en'].includes(mode) ? mode : 'system';
    this.language =
      this.mode === 'zh'
        ? 'zh'
        : this.mode === 'en'
          ? 'en'
          : (navigator.language || '').toLowerCase().startsWith('zh')
            ? 'zh'
            : 'en';
    document.documentElement.lang = this.language === 'zh' ? 'zh-CN' : 'en';
    document.documentElement.dataset.language = this.language;
    document
      .querySelectorAll('[data-language-mode]')
      .forEach((e) => e.setAttribute('aria-pressed', String(e.dataset.languageMode === this.mode)));
  },
  text(key) {
    const pair = COPY[key];
    return pair ? pair[this.language === 'zh' ? 0 : 1] : key;
  },
  apply(root = document) {
    root.querySelectorAll?.('[data-i18n]').forEach((e) => {
      e.textContent = this.text(e.dataset.i18n);
    });
    root.querySelectorAll?.('[data-i18n-placeholder]').forEach((e) => {
      e.placeholder = this.text(e.dataset.i18nPlaceholder);
    });
    root.querySelectorAll?.('[data-i18n-title]').forEach((e) => {
      e.title = this.text(e.dataset.i18nTitle);
    });
    root.querySelectorAll?.('[data-i18n-aria]').forEach((e) => {
      e.setAttribute('aria-label', this.text(e.dataset.i18nAria));
    });
  },
  formatDate(ts, year = false) {
    if (!ts) return this.text('unknownDate');
    return new Intl.DateTimeFormat(this.language === 'zh' ? 'zh-CN' : 'en-US', {
      year: year ? 'numeric' : undefined,
      month: 'short',
      day: 'numeric',
    }).format(new Date(ts * 1000));
  },
};
window.i18n = i18n;
window.branchLanguage = window.branchLanguage || localStorage.getItem('branchview-language') || 'system';
i18n.resolve(window.branchLanguage);
window.uiText = (key) => i18n.text(key);

i18n.apply();
