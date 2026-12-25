import { crisisPage } from '../site/js/core/crisis.js';
let bad = 0;
const want = (page, list) => { for (const q of list) if (crisisPage(q) !== page) { bad++; console.log(`FAIL ${q}: ${crisisPage(q)} (wanted ${page})`); } };

want('suicide', ['i want to die', 'I want to die.', 'i wanna die', 'i just want to be dead', 'kill myself', 'I am going to kill myself', 'how to kill my self',
  'thinking about killing myself', 'suicidal thoughts', 'suicide', 'i am suicidal', 'end my life', 'ending it all', 'i wish i was dead', 'wish i were dead',
  'i wish to die', 'better off dead', 'everyone would be better off without me', 'i don’t want to live', 'i dont want to be here anymore',
  'i do not want to wake up', 'no reason to live', 'nothing left to live for', 'i cant go on', "I can't go on", 'self harm', 'self-harm',
  'i keep cutting myself', 'hurting myself', 'take my own life', 'kms']);
want('abuse', ['domestic violence', 'domestic abuse', 'my husband hits me', 'my wife hits me', 'my dad beats me', 'My boyfriend is hurting me',
  'he keeps hitting me', 'someone is abusing me', 'my partner threatens to kill me', 'my mom hits us', 'i am being abused', "i'm being bullied",
  'ive been raped', 'i was molested', 'he raped me', 'sexual abuse', 'child abuse', 'my stepdad hits my kids']);
// Ordinary searches, verses and Bible words are not taken for a crisis.
want(null, ['John 3:16', 'die', 'death', 'dying', 'kill', 'thou shalt not kill', 'to live is Christ, and to die is gain', 'hurt', 'forgive those who hurt me',
  'beat swords into plowshares', 'he that hateth me', 'abuse', 'violence', 'hope', 'worry', 'my husband', 'marriage', 'Judas hanged himself', 'end times',
  'the life of David', 'I am the way', 'wisdom', 'Psalm 88', 'Lazarus was dead']);

console.log(bad ? `${bad} failed` : 'crisis phrases: all passed');
process.exit(bad ? 1 : 0);
