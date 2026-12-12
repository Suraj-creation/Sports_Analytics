// Keep links to the original one-page site usable on a subpath.
const previousSections = {
  '#experience':'./vision.html#experience',
  '#analytics':'./analytics.html#analytics',
  '#conversation':'./brief.html#conversation',
  '#investigation':'./analytics.html#investigation'
};
if (document.body.classList.contains('home') && previousSections[location.hash]) {
  location.replace(previousSections[location.hash]);
}
const menu = document.querySelector('.mobile-nav');
document.getElementById('current-year').textContent = new Date().getFullYear();
document.addEventListener('keydown', event => {
  if (menu.open && event.key === 'Escape') {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});
document.addEventListener('click', event => {
  if (!menu.contains(event.target) || event.target.closest('a')) menu.open = false;
});
document.addEventListener('focusin', event => {
  if (!menu.contains(event.target)) menu.open = false;
});

function choices(selector, key, options, update) {
  const buttons = document.querySelectorAll(selector);
  for (const button of buttons) {
    button.disabled = false;
    button.addEventListener('click', () => {
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button));
      update(options[button.dataset[key]]);
    });
  }
}
choices('[data-intent]', 'intent', {
  relive:'Find the exchange worth watching again, with the surrounding play still in view.',
  discover:'Look for two strokes that often appear together. Open the rallies to see how each sequence began.',
  improve:'Choose a late return and watch the shot before it with your coach. Where were you standing when your opponent hit the shuttle?'
}, copy => { document.getElementById('intent-description').textContent = copy; });

choices('[data-domain]', 'domain', {
  badminton:['A badminton exchange connects possible contacts, shot labels and rally boundaries on one court.',
    'Player identity and any disputed point can remain open for review.'],
  sports:['In basketball, two players might touch the ball without a change of possession. A useful record would have to distinguish a pass from a turnover.',
    'Future direction. A basketball implementation needs its own rules, labelled video and evaluation.'],
  workflows:['On a production line, a camera might record a component entering an inspection area. The useful event could be a second pass through the same station.',
    'Future direction. Each setting requires permission to record, clear event definitions and independent validation.']
}, ([text, detail]) => {
  const note = document.createElement('span');
  note.textContent = detail;
  document.getElementById('domain-description').replaceChildren(text, note);
});

const notes = document.querySelector('[data-toggle-notes]');
if (notes) {
  const panel = document.getElementById(notes.dataset.toggleNotes);
  notes.disabled = false;
  notes.setAttribute('aria-controls',panel.id);
  notes.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    notes.setAttribute('aria-expanded',String(!panel.hidden));
  });
}

const film = document.getElementById('tracking-film');
if (film) {
  const status = document.getElementById('film-status');
  const chapters = document.querySelectorAll('[data-film-time]');
  film.muted = true;
  const unavailable = () => {
    status.textContent = 'This reference clip is unavailable. The poster and description remain available.';
    film.controls = false;
    document.querySelector('.film-chapters').hidden = true;
  };
  for (const button of chapters) {
    button.disabled = false;
    button.addEventListener('click', () => {
      film.currentTime = Number(button.dataset.filmTime);
      film.play().catch(() => {
        if (film.error) unavailable();
        else status.textContent = 'Use the video controls to start playback.';
      });
    });
  }
  film.addEventListener('error', unavailable);
  // The supplied film may be absent from a portable checkout. Load only on demand.
  film.src = film.dataset.optionalClip;
  film.controls = true;
  status.textContent = '17-second supplied reference · Use the player to watch.';
}

const motion = matchMedia('(prefers-reduced-motion: reduce)');
if (!motion.matches && 'IntersectionObserver' in window) {
  const entry = new IntersectionObserver(entries => {
    for (const item of entries) {
      if (!item.isIntersecting) continue;
      entry.unobserve(item.target);
      if (motion.matches) continue;
      item.target.animate(
        item.target.matches('figure')
          ? [{clipPath:'inset(0 0 9% 0)'},{clipPath:'inset(0)'}]
          : [{transform:'translateY(16px)',opacity:.68},{transform:'none',opacity:1}],
        {duration:600,easing:'cubic-bezier(.18,.81,.22,1)'});
    }
  },{threshold:.1});
  document.querySelectorAll('.story h2,.duo h2,.horizon h2,.closing h2,.sequence,.wide-photo,.capture,.letter figure,.method h3')
    .forEach(element => entry.observe(element));
  motion.addEventListener('change', () => entry.disconnect(), {once:true});
}

async function hydrate() {
  const stage = document.querySelector('.opening');
  if (stage) (await import('./shuttle.js')).setupShuttle(stage);
  if (document.querySelector('.explorer-stage')) (await import('./vision.js')).setupVision();
  if (document.getElementById('brief-form')) (await import('./brief.js')).setupBrief();
  if (document.querySelector('.catalogue')) {
    const [catalogue, questions] = await Promise.all([import('./catalogue.js'),import('./investigation.js')]);
    catalogue.setupCatalogue();
    questions.setupInvestigation();
  }
}
hydrate().catch(() => {
  const warning = document.createElement('p');
  warning.className = 'wrap';
  warning.setAttribute('role','status');
  warning.textContent = 'Interactive controls could not load. Refresh this page to try again.';
  document.querySelector('main').prepend(warning);
});
