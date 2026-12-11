/* Run in the actual rendered local preview, at each target viewport. */
(() => {
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  const picker = document.querySelector('#day-picker');
  const group = document.querySelector('#group-picker');
  assert(picker && group, 'Day and group controls exist');
  assert(picker.options.length === 10, 'All Jan 30–Feb 8 days render');
  assert(group.getBoundingClientRect().height >= 44, 'Group selector has 44px target');
  const ids = [...document.querySelectorAll('[id]')].map(n => n.id);
  assert(new Set(ids).size === ids.length, 'Unique anchors');
  let cases = 0;
  for (const day of [...picker.options].map(o => o.value)) {
    picker.value = day; picker.dispatchEvent(new Event('change'));
    for (const selected of ['everyone', 'james', 'dave guni', 'dan con']) {
      group.value = selected; group.dispatchEvent(new Event('change'));
      const section = document.querySelector('.day:not([hidden])');
      assert(section.dataset.day === day, 'Selected day stays synchronized');
      assert(document.documentElement.scrollWidth <= innerWidth, 'No horizontal page overflow');
      const stops = [...section.querySelectorAll('.stop:not([hidden])')];
      if (selected !== 'everyone') {
        if (!stops.length) assert(section.querySelector('.day-summary').textContent.includes('Date-only'), 'Empty timed filter must not show another traveler’s start time');
        assert(stops.every(s => s.dataset.participants.split(' ').some(p => selected.split(' ').includes(p))), 'No other group stops leak into filter');
      }
      if (day === '2027-02-06') {
        if (selected === 'james') assert(stops.length > 0 && !section.querySelector('.group-milestone:not([hidden])'), 'James has only Mito route');
        if (selected === 'dave guni' || selected === 'dan con') {
          assert(stops.length === 0, 'Friends do not inherit Mito stops');
          assert(section.querySelector('.group-milestone:not([hidden])').textContent.includes('Kamakura'), 'Friends see Kamakura');
          assert(document.querySelector('#next-navigate').hidden, 'No fabricated friend route');
        }
        if (selected === 'everyone') assert(document.querySelector('.next-card').hidden, 'No competing next-up for parallel plans');
      }
      if (day === '2027-02-03' && selected === 'dan con') {
        const context = [...section.querySelectorAll('.group-milestone:not([hidden])')];
        const nakano = context.find(n => n.textContent.includes('Nakano Broadway'));
        assert(nakano && nakano.dataset.participants === 'dan', 'Nakano belongs to Dan only');
        assert(context.some(n => n.textContent.includes('conditional')), 'Evening arrival caveat is visible');
      }
      cases++;
    }
  }
  picker.value='2027-02-04'; picker.dispatchEvent(new Event('change'));
  group.value='everyone'; group.dispatchEvent(new Event('change'));
  const shared=document.querySelector('.day:not([hidden])');
  assert(shared.querySelectorAll('.group-lane').length===1, 'Together days combine schedule');
  document.querySelector('[data-tab="planning"]').click();
  assert(!document.querySelector('#planning-view').hidden, 'Planning remains usable');
  assert(document.querySelector('#download-day'), 'Offline download preserved');
  const summaries=JSON.parse(document.querySelector('#day-summaries').textContent);
  assert(summaries['2027-02-06'].includes('Kamakura') && !summaries['2027-02-06'].includes('Nakano'), 'Offline day context is scoped');
  assert(document.querySelector('#itinerary-text').textContent.includes('Kamakura'), 'AI text includes group plan');
  document.querySelector('[data-tab="today"]').click();
  return {viewport:innerWidth, cases, dates:picker.options.length, groups:group.options.length, anchors:ids.length, passed:true};
})()
