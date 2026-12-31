// Ελέγχει ότι οι ερωτήσεις βρίσκουν το σωστό έγγραφο. Τρέχει με: node tests/search.test.mjs
import fs from 'node:fs';
import assert from 'node:assert/strict';
const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const feks = JSON.parse(html.match(/id="data">([\s\S]*?)<\/script>/)[1]).feks;
const search = JSON.parse(fs.readFileSync(new URL('../search.json', import.meta.url), 'utf8'));
for (const f of feks) {
  assert.ok(search[f.url], `Λείπει από το search.json: ${f.title}`);
  assert.ok(!f.ask && !f.words, `Τα κρυφά πεδία ανήκουν στο search.json: ${f.title}`);
  const { ask, words, qa } = search[f.url];
  Object.assign(f, { ask, words, qa });
}
const norm = html.match(/^const norm=.*$/m)[0], engine = html.match(/\/\/ search:start.*\n([\s\S]*?)\/\/ search:end/)[1];
const { rank, indexed, matching, answer } = new Function(`${norm}\n${engine}\nreturn{rank,indexed,matching,answer}`)();
const ix = indexed(feks), id = f => f.no.includes('΄') ? `${f.no}/${f.date.slice(0, 4)}` : f.act;
const find = q => rank(ix, q).map(id);

// Σταθεροί κανόνες
assert.deepEqual(find('5130'), ['Β΄ 5130/2024']);
assert.deepEqual(find('δείξε μου το ΦΕΚ 5.237'), ['Β΄ 5237/2026']);
for (const q of ['απουσία', 'απουσίες', 'ΑΠΟΥΣΙΩΝ']) assert.equal(find(q)[0], 'Β΄ 5130/2024', q);
for (const q of ['', '???', 'τι', 'και για το', '<b>', 'asdf qwerty']) assert.deepEqual(find(q), [], q);
// Πραγματική προφορική ερώτηση που έβγαζε πρώτα τα σχολικά προγράμματα
assert.equal(find('θέλω να μάθω για τις απουσίες ενός παιδιού')[0], 'Β΄ 5130/2024');
// Το σημείο που απαντά στην ερώτηση ξεχωρίζει μέσα στην κάρτα
const trip = feks.find(f => f.no === 'Β΄ 5237');
const escorts = matching(ix, trip, 'Πόσους συνοδούς θέλω για εκδρομή;');
assert.equal(escorts.length, 1);
assert.match(escorts[0], /^Συνοδοί: ένας ανά 25/);
assert.deepEqual(matching(ix, trip, ''), []);
assert.deepEqual(matching(ix, trip, 'τι καιρό κάνει'), []);
// Έγγραφο χωρίς τα κρυφά πεδία βρίσκεται από τον τίτλο του
assert.equal(rank(indexed(feks.map(({ ask, words, qa, ...f }) => f)), 'Τι επιτρέπεται στο κυλικείο;')[0].title, 'Κυλικείο: τι επιτρέπεται να πουλάει');

// Κάθε γραμμένη ερώτηση βρίσκει το έγγραφό της και τη δική της απάντηση
let said = 0;
for (const f of feks) for (const x of f.qa || []) {
  assert.ok(x.a && x.art && x.q.length, `Ελλιπής απάντηση: ${x.q[0]}`);
  for (const q of x.q) {
    said++;
    assert.ok(rank(ix, q).includes(f), `Δεν βρέθηκε το έγγραφο: ${q}`);
    assert.equal(answer(f, q).sure?.q[0], x.q[0], `Λάθος απάντηση: ${q}`);
  }
}
console.log(`Ερωτήσεις με έτοιμη απάντηση: ${said}.`);

// Πραγματικές ερωτήσεις: tests/questions.json
const all = JSON.parse(fs.readFileSync(new URL('questions.json', import.meta.url), 'utf8'));
let top3 = 0, top1 = 0, quiet = 0;
const real = all.filter(x => x.docs.length), other = all.filter(x => !x.docs.length), known = new Set(feks.map(id));
for (const { q, docs, say } of all) {
  // say: η απάντηση που πρέπει να δοθεί, ή έστω να προταθεί στο «Μήπως ρωτάς»
  if (say) {
    const { sure, maybe } = answer(feks.find(f => id(f) === docs[0]), q);
    assert.ok(sure ? sure.q[0] === say : maybe.some(x => x.q[0] === say), `Δεν προτάθηκε η σωστή απάντηση: ${q}`);
  }
  for (const d of docs) assert.ok(known.has(d), `Άγνωστο έγγραφο: ${d}`);
  const r = find(q), ok = docs.length ? r.some(x => docs.includes(x)) : !r.length;
  if (docs.length) { top3 += ok; top1 += docs.includes(r[0]) } else quiet += ok;
  if (!ok) console.log(`ΑΣΤΟΧΙΑ  ${q}\n   ήθελε: ${docs.join(', ') || 'τίποτα'}\n   βρήκε: ${r.join(', ') || 'τίποτα'}`);
}
console.log(`Στα 3 πρώτα: ${top3}/${real.length}. Πρώτο: ${top1}/${real.length}. Άσχετες που έμειναν χωρίς απάντηση: ${quiet}/${other.length}.`);
assert.ok(top3 >= real.length * .9, 'Κάτω από τον στόχο 90%');
assert.equal(quiet, other.length, 'Απάντησε σε άσχετη ερώτηση');
