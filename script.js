const form = document.querySelector('.lead-card');
const toast = document.querySelector('.toast');

if (!window.CUSTOM_FORM_HANDLER) form?.addEventListener('submit', (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  toast.textContent = form.dataset.fxSuccess || 'Спасибо! Заявка принята — менеджер свяжется с вами.';
  toast.classList.add('is-visible');
  form.reset();
  window.setTimeout(() => toast.classList.remove('is-visible'), 4200);
});

if (!window.CUSTOM_QUIZ_HANDLER) {
const defaultQuizSteps = [
  { question: 'На какие маркетплейсы нужно отгрузить товары?', options: ['Wildberries', 'Ozon', 'Яндекс Маркет', 'Мегамаркет', 'Лемана ПРО', 'Авито', 'Lamoda', 'М.Видео'], multi: true },
  { question: 'Какое количество единиц нужно обработать?', options: ['500–1 000', '1 001–3 000', '3 001–5 000', 'Более 5 000'], multi: false },
  { question: 'Какие услуги вам нужны?', options: ['Полный цикл фулфилмента', 'Упаковка и маркировка', 'Хранение', 'Доставка на маркетплейсы'], multi: true },
  { question: 'Когда планируете начать?', options: ['Нужно сейчас', 'В течение 2 недель', 'В течение месяца', 'На будущее'], multi: false },
  { question: 'Как с вами удобнее связаться?', options: ['Позвонить', 'WhatsApp', 'Telegram'], multi: false }
];

const quizSteps = window.QUIZ_STEPS || defaultQuizSteps;
const quizCountsContact = window.QUIZ_COUNT_CONTACT === true;
const quizTotalSteps = quizSteps.length + (quizCountsContact ? 1 : 0);
const quizNextLabel = window.QUIZ_NEXT_LABEL || 'Следующий вопрос';
const quizToContactLabel = window.QUIZ_TO_CONTACT_LABEL || 'Перейти к контактам';
const quizContactTitle = window.QUIZ_CONTACT_TITLE || 'Оставьте контакты для получения расчета';
const quizSubmitLabel = window.QUIZ_SUBMIT_LABEL || 'Получить предварительный расчёт';
const quizSuccess = window.QUIZ_SUCCESS || 'Свяжемся в течение 30 минут.';

const quizContent = document.querySelector('#quizContent');
const quizStepNumber = document.querySelector('#quizStepNum');
const quizProgress = document.querySelector('#quizProgress');
const quizTotal = document.querySelector('#quizTotal');
const quizNext = document.querySelector('#quizNext');
const quizBack = document.querySelector('#quizBack');
const quizHint = document.querySelector('.quiz__hint');
const quizAnswers = quizSteps.map(() => []);
// Поле описания (step.note) и контакт шага со способом связи (step.contact)
// живут вне разметки, чтобы перерисовка и «Назад» их не стирали.
const quizNotes = quizSteps.map(() => '');
// Ветка шага (step.alt) — как в рантайме Тильды: если в шаге alt.from выбраны
// только варианты из alt.when, вместо диапазонов поле объёма и выбор единицы.
const quizAltChoice = quizSteps.map(() => '');
const quizAltValue = quizSteps.map(() => '');
const quizExclusives = (step) => (step.exclusive ? [].concat(step.exclusive) : []);
function quizAltActive(index) {
  const alt = quizSteps[index].alt;
  if (!alt) return false;
  const source = quizAnswers[alt.from || 0] || [];
  return source.length > 0 && source.every((value) => alt.when.includes(value));
}
let quizContactName = '';
let quizContactValue = '';
let quizStep = 0;
let quizStage = 'questions';

function renderQuizProgress(activeIndex) {
  if (!quizProgress) return;
  quizProgress.innerHTML = Array.from({ length: quizTotalSteps }, (item, index) => `<i class="${index <= activeIndex ? 'is-done' : ''}"></i>`).join('');
}

if (quizTotal) quizTotal.textContent = String(quizTotalSteps).padStart(2, '0');

function renderQuiz() {
  if (!quizContent) return;

  if (quizStage === 'done') {
    quizContent.innerHTML = `<div class="quiz__question">${window.QUIZ_SUCCESS_TOAST || `Спасибо! ${quizSuccess}`}</div>`;
    renderQuizProgress(quizSteps.length);
    quizHint?.classList.add('is-hidden');
    if (quizBack) quizBack.hidden = true;
    if (quizNext) quizNext.hidden = true;
    return;
  }

  if (quizStage === 'contact') {
    const isTelegram = (quizAnswers[quizSteps.length - 1] || []).includes('Telegram');
    const contactType = isTelegram ? 'text' : 'tel';
    const contactPlaceholder = isTelegram ? 'Телефон или @username' : '+7 (___) ___-__-__';
    quizContent.innerHTML = `<div class="quiz__question">${quizContactTitle}</div><div class="quiz__contact"><input type="text" placeholder="Ваше имя"><input type="${contactType}" placeholder="${contactPlaceholder}"></div><p class="quiz__privacy">Нажимая на кнопку, вы соглашаетесь с <a href="/politika-konfidencialnosti/">политикой конфиденциальности</a> и <a href="/terms/">условиями использования</a></p>`;
    renderQuizProgress(quizSteps.length);
    if (quizStepNumber) quizStepNumber.textContent = String(quizTotalSteps).padStart(2, '0');
    quizHint?.classList.add('is-hidden');
    if (quizBack) quizBack.disabled = false;
    if (quizNext) quizNext.innerHTML = `${quizSubmitLabel} <span>↗</span>`;
    return;
  }

  const step = quizSteps[quizStep];
  if (!step) return;
  const attr = (value) => String(value || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
  if (quizAltActive(quizStep)) {
    const alt = step.alt;
    const unknown = quizAltChoice[quizStep] === alt.unknown;
    quizContent.innerHTML = `<div class="quiz__question">${alt.question || step.question}</div>${alt.sub ? `<p class="quiz__sub">${alt.sub}</p>` : ''}<div class="quiz__contact quiz__contact--note"><label><span class="quiz__note-label">${alt.field}</span><input name="quiz-volume" inputmode="decimal" autocomplete="off" placeholder="${unknown ? 'Не требуется' : 'Например, 20'}" value="${attr(unknown ? '' : quizAltValue[quizStep])}"${unknown ? ' disabled' : ''}></label></div><div class="quiz__options">${alt.units.concat(alt.unknown).map((option) => `<button class="quiz__option${quizAltChoice[quizStep] === option ? ' selected' : ''}" type="button" data-alt="1">${option}</button>`).join('')}</div><p class="quiz__error" role="alert"></p>`;
    if (quizStepNumber) quizStepNumber.textContent = String(quizStep + 1).padStart(2, '0');
    renderQuizProgress(quizStep);
    quizHint?.classList.remove('is-hidden');
    if (quizHint) quizHint.textContent = 'Укажите объём и единицу или отметьте, что объём пока неизвестен';
    if (quizBack) quizBack.disabled = quizStep === 0;
    if (quizNext) quizNext.innerHTML = `${quizNextLabel} <span>→</span>`;
    return;
  }
  let extra = '';
  if (step.note) {
    extra += `<div class="quiz__contact quiz__contact--note"><label><span class="quiz__note-label">${step.note}</span><input name="quiz-note" autocomplete="off" placeholder="Необязательно" value="${attr(quizNotes[quizStep])}"></label></div>`;
  }
  if (step.contact) {
    const channel = quizAnswers[quizStep][0] || '';
    const telegram = channel === 'Telegram';
    const placeholder = telegram ? 'Телефон или @username' : (channel ? '+7 (___) ___-__-__' : 'Сначала выберите способ связи');
    extra += `<div class="quiz__contact"><label><span class="sr-only">Ваше имя</span><input name="quiz-name" autocomplete="name" placeholder="Ваше имя — необязательно" value="${attr(quizContactName)}"></label><label><span class="sr-only">Контакт</span><input name="quiz-contact" ${telegram ? 'type="text" data-raw="true" autocomplete="off"' : 'type="tel" inputmode="tel" autocomplete="tel"'} placeholder="${placeholder}" value="${attr(quizContactValue)}" ${channel ? '' : 'disabled'}></label></div><p class="quiz__privacy">Нажимая на кнопку, вы соглашаетесь с <a href="privacy-policy.html">политикой конфиденциальности</a> и <a href="terms.html">условиями использования</a></p>`;
  }
  quizContent.innerHTML = `<div class="quiz__question">${step.question}</div>${step.sub ? `<p class="quiz__sub">${step.sub}</p>` : ''}<div class="quiz__options">${step.options.map((option) => `<button class="quiz__option${quizAnswers[quizStep].includes(option) ? ' selected' : ''}" type="button">${option}</button>`).join('')}</div>${extra}<p class="quiz__error" role="alert"></p>`;
  if (quizStepNumber) quizStepNumber.textContent = String(quizStep + 1).padStart(2, '0');
  renderQuizProgress(quizStep);
  quizHint?.classList.remove('is-hidden');
  if (quizHint) quizHint.textContent = step.hint || (step.multi ? 'Можно выбрать несколько вариантов' : 'Выберите один вариант');
  if (quizBack) quizBack.disabled = quizStep === 0;
  if (quizNext) quizNext.innerHTML = step.contact ? `${quizSubmitLabel} <span>↗</span>` : (quizStep === quizSteps.length - 1 ? `${quizToContactLabel} <span>→</span>` : `${quizNextLabel} <span>→</span>`);
}

quizContent?.addEventListener('click', (event) => {
  const option = event.target.closest('.quiz__option');
  if (!option || quizStage !== 'questions') return;
  const answers = quizAnswers[quizStep];
  const position = answers.indexOf(option.textContent);
  const step = quizSteps[quizStep];
  if (option.hasAttribute('data-alt')) {
    quizAltChoice[quizStep] = quizAltChoice[quizStep] === option.textContent ? '' : option.textContent;
    renderQuiz();
    return;
  }
  if (step.contact) {
    answers.splice(0, answers.length, option.textContent);
    renderQuiz();
    return;
  }
  const own = quizExclusives(step);
  if (own.length) {
    if (own.includes(option.textContent)) answers.splice(0, answers.length, ...(position === -1 ? [option.textContent] : []));
    else {
      for (let i = answers.length - 1; i >= 0; i -= 1) if (own.includes(answers[i])) answers.splice(i, 1);
      if (position === -1) answers.push(option.textContent);
      else answers.splice(answers.indexOf(option.textContent), 1);
    }
    renderQuiz();
    return;
  }
  if (!quizSteps[quizStep].multi) {
    quizContent.querySelectorAll('.quiz__option').forEach((other) => { if (other !== option) other.classList.remove('selected'); });
    answers.length = 0;
    if (position === -1) {
      option.classList.add('selected');
      answers.push(option.textContent);
    } else {
      option.classList.remove('selected');
    }
    return;
  }
  option.classList.toggle('selected');
  if (position === -1) answers.push(option.textContent);
  else answers.splice(position, 1);
});

quizContent?.addEventListener('input', (event) => {
  if (event.target.name === 'quiz-note') quizNotes[quizStep] = event.target.value;
  if (event.target.name === 'quiz-name') quizContactName = event.target.value;
  if (event.target.name === 'quiz-contact') quizContactValue = event.target.value;
  if (event.target.name === 'quiz-volume') quizAltValue[quizStep] = event.target.value;
  const error = quizContent.querySelector('.quiz__error');
  if (error) error.textContent = '';
});

function quizContactError(channel) {
  const value = quizContactValue.trim();
  const rawDigits = value.replace(/\D/g, '');
  const digits = value.startsWith('+7')
    ? rawDigits.slice(1)
    : (rawDigits.length >= 11 && /^[78]/.test(rawDigits) ? rawDigits.slice(1) : rawDigits);
  if (!value) return 'Укажите контакт для связи.';
  if (channel === 'Telegram') {
    if (!/^@[A-Za-z0-9_]{5,32}$/.test(value) && digits.length !== 10) return 'Укажите номер телефона или Telegram username в формате @username.';
  } else if (digits.length !== 10) return 'Введите номер телефона полностью.';
  return '';
}

quizNext?.addEventListener('click', () => {
  const step = quizSteps[quizStep];
  const error = quizContent?.querySelector('.quiz__error');
  if (quizStage === 'questions' && quizAltActive(quizStep)) {
    const alt = step.alt;
    const choice = quizAltChoice[quizStep];
    let message = '';
    if (!choice) message = `Выберите единицу объёма или «${alt.unknown}».`;
    else if (choice !== alt.unknown && !(parseFloat(quizAltValue[quizStep].replace(',', '.')) > 0)) message = 'Укажите объём числом.';
    if (message) {
      if (error) error.textContent = message;
      return;
    }
    quizStep += 1;
    renderQuiz();
    return;
  }
  // Как и рантайм Тильды: без ответа на текущий вопрос дальше не пускаем.
  if (quizStage === 'questions' && !quizAnswers[quizStep].length) {
    if (error) error.textContent = step.contact ? 'Выберите способ связи.' : 'Выберите хотя бы один вариант.';
    return;
  }
  if (quizStage === 'questions' && step.contact) {
    const message = quizContactError(quizAnswers[quizStep][0]);
    if (message) {
      if (error) error.textContent = message;
      quizContent.querySelector('[name="quiz-contact"]')?.focus();
      return;
    }
    quizStage = 'done';
    renderQuiz();
    return;
  }
  if (quizStage === 'contact') quizStage = 'done';
  else if (quizStep < quizSteps.length - 1) quizStep += 1;
  else quizStage = 'contact';
  renderQuiz();
});

quizBack?.addEventListener('click', () => {
  if (quizStage === 'contact') quizStage = 'questions';
  else if (quizStep > 0) quizStep -= 1;
  else return;
  renderQuiz();
});

renderQuiz();
}

document.querySelectorAll('.faq__list article > button').forEach((button) => {
  button.addEventListener('click', () => {
    const item = button.parentElement;
    /* data-multiple — ответы раскрываются независимо, несколько сразу */
    if (item.closest('.faq__list').hasAttribute('data-multiple')) {
      item.classList.toggle('is-open');
      return;
    }
    const wasOpen = item.classList.contains('is-open');
    document.querySelectorAll('.faq__list article').forEach((faqItem) => faqItem.classList.remove('is-open'));
    if (!wasOpen) item.classList.add('is-open');
  });
});

const finalForm = document.querySelector('.final-form');
if (!window.CUSTOM_FORM_HANDLER) finalForm?.addEventListener('submit', (event) => {
  event.preventDefault();
  if (!finalForm.reportValidity()) return;
  toast.textContent = finalForm.dataset.fxSuccess || 'Спасибо! Заявка принята — менеджер свяжется с вами.';
  toast.classList.add('is-visible');
  finalForm.reset();
  window.setTimeout(() => toast.classList.remove('is-visible'), 4200);
});

const backToTop = document.querySelector('.back-to-top');
window.addEventListener('scroll', () => backToTop?.classList.toggle('is-visible', window.scrollY > 400), { passive: true });
backToTop?.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

const flowSteps = [...document.querySelectorAll('.steps__flow .step')];

function updateFlowSteps() {
  const threshold = window.innerHeight * 0.68;
  flowSteps.forEach((item) => item.classList.toggle('is-passed', item.getBoundingClientRect().top < threshold));
}

if (flowSteps.length) {
  window.addEventListener('scroll', updateFlowSteps, { passive: true });
  window.addEventListener('resize', updateFlowSteps, { passive: true });
  updateFlowSteps();
}

const priceTabs = [...document.querySelectorAll('.pricetab')];
const pricePanels = [...document.querySelectorAll('.pricelist')];

function activatePriceTab(index) {
  priceTabs.forEach((item, itemIndex) => {
    const active = itemIndex === index;
    item.classList.toggle('is-active', active);
    item.setAttribute('aria-selected', String(active));
  });
  pricePanels.forEach((panel, panelIndex) => {
    const active = panelIndex === index;
    panel.classList.toggle('is-active', active);
    panel.hidden = !active;
  });
}

function activatePriceHash(scroll = false) {
  if (!window.location.hash) return;
  const target = document.getElementById(window.location.hash.slice(1));
  const panel = target?.closest('.pricelist');
  const index = pricePanels.indexOf(panel);
  if (index < 0) return;
  activatePriceTab(index);
  if (scroll) window.requestAnimationFrame(() => target.scrollIntoView({ block: 'center' }));
}

priceTabs.forEach((tab, index) => {
  tab.addEventListener('click', () => activatePriceTab(index));
});

window.addEventListener('hashchange', () => activatePriceHash(true));
activatePriceHash();

/* Ссылка на вкладку прайса (href="#id-панели") открывает её и тогда, когда адрес
   уже совпадает и hashchange не срабатывает. Панель показываем до перехода по якорю. */
document.addEventListener('click', (event) => {
  const link = event.target.closest('a[href^="#"]');
  const panel = link && document.getElementById(link.getAttribute('href').slice(1));
  const index = pricePanels.indexOf(panel);
  if (index >= 0) activatePriceTab(index);
});

const siteHeader = document.querySelector('.site-header');
window.addEventListener('scroll', () => siteHeader?.classList.toggle('is-stuck', window.scrollY > 10), { passive: true });
const menuButton = document.querySelector('.menu-button');

function setMenu(open) {
  if (!siteHeader || !menuButton) return;
  siteHeader.classList.toggle('is-open', open);
  menuButton.setAttribute('aria-expanded', String(open));
}

menuButton?.addEventListener('click', () => setMenu(!siteHeader.classList.contains('is-open')));

document.querySelectorAll('.main-nav a').forEach((link) => link.addEventListener('click', () => setMenu(false)));

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') setMenu(false);
});

window.addEventListener('resize', () => {
  if (window.innerWidth > 1180) setMenu(false);
}, { passive: true });

/* Окно «Заказать звонок»: кнопка в шапке, в мобильном меню и в подвале.
   В Тильде то же поведение даёт рантайм (tilda/fx-runtime.js), там заявка уходит
   в ту же форму-приёмник, что и заявки из форм расчета. */
const callbackDialog = document.querySelector('.callback');
const callbackPhonePattern = /^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$/;

function callbackFormatPhone(value, isDeleting = false) {
  const trimmed = String(value || '').trim();
  if (!trimmed) return '';
  if (trimmed === '+') return isDeleting ? '' : '+';
  const rawDigits = trimmed.replace(/\D/g, '');
  if (!rawDigits) return '';
  let digits = rawDigits;
  if (trimmed.startsWith('+7')) {
    digits = rawDigits.slice(1);
    if (!trimmed.startsWith('+7 (') && digits.length >= 11 && (digits[0] === '7' || digits[0] === '8')) {
      digits = digits.slice(1);
    }
    if (!digits) return isDeleting ? '' : '+7 ';
  } else if (rawDigits === '7' || rawDigits === '8') {
    return isDeleting ? '' : '+7 ';
  } else if (rawDigits.length >= 11 && (rawDigits[0] === '7' || rawDigits[0] === '8')) {
    digits = rawDigits.slice(1);
  }
  digits = digits.slice(0, 10);
  let result = `+7 (${digits.slice(0, 3)}`;
  if (digits.length >= 4) result += `) ${digits.slice(3, 6)}`;
  if (digits.length >= 7) result += `-${digits.slice(6, 8)}`;
  if (digits.length >= 9) result += `-${digits.slice(8, 10)}`;
  return result;
}

function openCallback() {
  if (!callbackDialog) return;
  setMenu(false);
  callbackDialog.querySelector('.callback__step').hidden = false;
  callbackDialog.querySelector('.callback__done').hidden = true;
  if (typeof callbackDialog.showModal === 'function') callbackDialog.showModal();
  else callbackDialog.setAttribute('open', '');
  callbackDialog.querySelector('input[name="name"]')?.focus();
}

function closeCallback() {
  if (!callbackDialog) return;
  if (typeof callbackDialog.close === 'function') callbackDialog.close();
  else callbackDialog.removeAttribute('open');
}

document.addEventListener('click', (event) => {
  if (event.target.closest('[data-callback-open]')) openCallback();
  else if (event.target.closest('[data-callback-close]')) closeCallback();
});

/* Клик по затемнению вокруг окна закрывает его */
callbackDialog?.addEventListener('click', (event) => {
  if (event.target === callbackDialog) closeCallback();
});

const callbackForm = callbackDialog?.querySelector('.callback__form');

callbackForm?.addEventListener('input', (event) => {
  const field = event.target;
  const isDeleting = Boolean(event.inputType && event.inputType.startsWith('delete'));
  /* Маску ставит forms.js, если он подключен; иначе — здесь */
  if (field.type === 'tel' && typeof formatPhone !== 'function') field.value = callbackFormatPhone(field.value, isDeleting);
  field.removeAttribute('aria-invalid');
});

callbackForm?.addEventListener('submit', (event) => {
  event.preventDefault();
  if (callbackForm.querySelector('.hp-field input')?.value) return;
  const name = callbackForm.querySelector('input[name="name"]');
  const phone = callbackForm.querySelector('input[name="phone"]');
  const invalid = [name, phone].filter((field) => !field.value.trim() || (field === phone && !callbackPhonePattern.test(field.value.trim())));
  [name, phone].forEach((field) => field.toggleAttribute('aria-invalid', invalid.includes(field)));
  if (invalid.length) {
    invalid[0].focus();
    return;
  }
  callbackForm.reset();
  callbackDialog.querySelector('.callback__step').hidden = true;
  const doneTitle = callbackDialog.querySelector('.callback__done .callback__title');
  if (doneTitle && callbackForm.dataset.fxSuccess) doneTitle.textContent = callbackForm.dataset.fxSuccess;
  callbackDialog.querySelector('.callback__done').hidden = false;
});

/* Вакансии: если карточек не осталось, вместо перечня выводится текст «Сейчас открытых вакансий нет» */
const jobsSection = document.querySelector('.jobs');
if (jobsSection && !jobsSection.querySelector('.job')) {
  jobsSection.hidden = true;
  const noJobs = document.querySelector('.vac-empty');
  if (noJobs) noJobs.hidden = false;
}

/* Виджеты отзывов (data-review-widget): iframe создается, только когда блок доходит до экрана,
   чтобы сторонние скрипты не тормозили загрузку страницы. Скрытый блок (hidden) не грузится. */
function loadReviewWidget(holder) {
  if (holder.dataset.loaded) return;
  holder.dataset.loaded = '1';
  const frame = document.createElement('iframe');
  frame.src = holder.dataset.reviewWidget;
  frame.title = holder.dataset.reviewTitle || 'Отзывы';
  frame.loading = 'lazy';
  holder.append(frame);
}

const reviewWidgets = [...document.querySelectorAll('[data-review-widget]')].filter((holder) => !holder.hidden && !holder.closest('[hidden]'));
if ('IntersectionObserver' in window) {
  const widgetObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      loadReviewWidget(entry.target);
      widgetObserver.unobserve(entry.target);
    });
  }, { rootMargin: '300px 0px' });
  reviewWidgets.forEach((holder) => widgetObserver.observe(holder));
} else {
  reviewWidgets.forEach(loadReviewWidget);
}

/* Благодарственные письма: превью открывается в увеличенном виде */
const lightbox = document.querySelector('.lightbox');
document.addEventListener('click', (event) => {
  const thumb = event.target.closest('[data-lightbox]');
  if (thumb && lightbox) {
    const image = lightbox.querySelector('.lightbox__img');
    image.src = thumb.dataset.lightbox;
    image.alt = thumb.querySelector('img')?.alt || '';
    lightbox.querySelector('.lightbox__caption').textContent = thumb.dataset.lightboxCaption || '';
    lightbox.showModal();
    return;
  }
  if (event.target.closest('[data-lightbox-close]') || event.target === lightbox) lightbox?.close();
});

/* Блог: автоматическое оглавление статьи (H2/H3 основного текста + заголовок FAQ),
   подсветка текущего раздела, мобильное сворачивание, время чтения и метаданные формы. */
(() => {
  const layout = document.querySelector('.article-layout');
  const prose = document.querySelector('.article-prose');
  if (layout && prose) {
    const headings = [...layout.querySelectorAll('.article-prose h2[id], .article-prose h3[id], .article-faq h2[id]')]
      .filter((el) => !el.closest('.article-cta-inline, .about-author, #cta, .blog-also'));
    const desktopToc = layout.querySelector('.article-toc');
    const desktopList = layout.querySelector('#articleTocList');
    const mobileToc = layout.querySelector('#articleTocMobile');
    const mobileBtn = layout.querySelector('#articleTocMobileBtn');
    const mobileBody = layout.querySelector('#articleTocMobileBody');

    if (headings.length < 3) {
      if (desktopToc) desktopToc.hidden = true;
      if (mobileToc) mobileToc.hidden = true;
      layout.classList.add('article-layout--no-toc');
    } else {
      const renderLinks = (container) => {
        if (!container) return;
        container.innerHTML = headings.map((h) => {
          const cls = h.tagName === 'H3' ? ' class="article-toc__lvl3"' : '';
          return `<a href="#${h.id}"${cls}>${h.textContent.trim()}</a>`;
        }).join('');
      };
      renderLinks(desktopList);
      renderLinks(mobileBody);

      const desktopLinks = desktopList ? [...desktopList.querySelectorAll('a')] : [];
      const syncToc = () => {
        const pos = window.scrollY + 140;
        let current = headings[0];
        headings.forEach((el) => {
          if (el.getBoundingClientRect().top + window.scrollY <= pos) current = el;
        });
        desktopLinks.forEach((a) => {
          const active = Boolean(current && a.getAttribute('href') === `#${current.id}`);
          a.classList.toggle('is-active', active);
          if (active) a.setAttribute('aria-current', 'true');
          else a.removeAttribute('aria-current');
        });
      };
      window.addEventListener('scroll', syncToc, { passive: true });
      syncToc();

      mobileBtn?.addEventListener('click', () => {
        const open = mobileToc.classList.toggle('is-open');
        mobileBtn.setAttribute('aria-expanded', String(open));
      });
      mobileBody?.addEventListener('click', (event) => {
        if (!event.target.closest('a')) return;
        mobileToc.classList.remove('is-open');
        mobileBtn?.setAttribute('aria-expanded', 'false');
      });
    }

    const readingEl = document.querySelector('[data-reading-time]');
    if (readingEl) {
      const clone = prose.cloneNode(true);
      clone.querySelectorAll('.article-cta-inline, .article-toc-mobile').forEach((n) => n.remove());
      const faqText = layout.querySelector('.article-faq')?.textContent || '';
      const chars = (clone.textContent + ' ' + faqText).replace(/\s+/g, ' ').trim().length;
      const mins = Math.max(1, Math.round(chars / 1500));
      const mod10 = mins % 10;
      const mod100 = mins % 100;
      const word = (mod10 === 1 && mod100 !== 11) ? 'минута' : (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) ? 'минуты' : 'минут';
      readingEl.textContent = `${mins} ${word} чтения`;
    }

    const pageTitle = document.querySelector('h1')?.textContent.trim();
    document.querySelectorAll('form input[name="article_title"]').forEach((input) => {
      if (pageTitle) input.value = pageTitle;
    });
    document.querySelectorAll('form input[name="page_url"]').forEach((input) => {
      if (/^https?:/.test(window.location.href)) input.value = window.location.href;
    });
  }

  /* Страница эксперта: если статей автора нет, блок «Статьи автора» скрывается целиком. */
  const authorPosts = document.querySelector('.author-posts');
  if (authorPosts && !authorPosts.querySelector('.blog-card')) {
    authorPosts.hidden = true;
  }
})();
