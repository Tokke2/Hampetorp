/**
 * HAMPETORP – allt backend i ren JavaScript (Google Apps Script).0 kr.
 * Innehåller: global uppropsräknare, auto-tips till NA vid1000, kravbrev till
 * politikerna (KS+KF+ledamöterna i bcc), testmail och sociala medier.
 *
 * Deploy: se LÄS-MIG.md – klistra in webb-appens URL i adminpanelen efteråt.
 *
 * Publikt:   GET  ?action=antal
 *            POST {action:'underskrift', namn, epost, ort}
 *            POST {action:'krav', namn, till:'ks'|'kf', amne, text}
 * Admin:     POST {kod:'bw-admin', action:'hamta'|'testmail'|'social-status'|
 *            'social-koppla'|'social-testa'|'social-publicera'|'spara-ledamoter'}
 */
var KODER = {'bw-admin': true, 'hampetorp2026': true};
var NA = 'nyhet@na.se';
var KS = 'kommunstyrelsen@orebro.se';
var KF = 'kommun@orebro.se';
var MAX = 1000;
var LEDAMOTER = 'abdulrahman.ibrahim.muhammed@orebro.se,alexandra.royal@orebro.se,alva.axewill@orebro.se,anders.hagstrom@orebro.se,anders.ahrlin@orebro.se,anna.lundberg@orebro.se,anton.johansson@orebro.se,bo.ammer@orebro.se,carola.sunesson@orebro.se,christian.douhan@orebro.se,christopher.hedbom.rydaeus@orebro.se,daniel.ekblad@orebro.se,daniel.spiik@orebro.se,denise.ljunggren@orebro.se,elias.hallman@orebro.se,elin.terenius@orebro.se,elisabeth.malmqvist@orebro.se,elisabeth.nilesol@orebro.se,ellen.leijen@orebro.se,emelie.jaxell@orebro.se,eva.e.eriksson@orebro.se,florencia.aroca.lopez@orebro.se,glenn.roswall@orebro.se,helena.stahl@orebro.se,jan.zetterqvist@orebro.se,jesper.levin@orebro.se,jessica.ekerbring@orebro.se,jimmy.nordengren@orebro.se,johan.kumlin@orebro.se,john.johansson@orebro.se,jonas.haard@orebro.se,karolina.wallstrom@orebro.se,kemal.hoso@orebro.se,lars.skoghall@orebro.se,lea.strandberg@orebro.se,leo.magnusson@orebro.se,linn.josefsson@orebro.se,lisa.andersson.allarud@orebro.se,lucas.holmberg@orebro.se,lukas.ostlundh@orebro.se,madelene.spinord.semenets@orebro.se,madelene.vikstrom@orebro.se,marcus.willen.ode@orebro.se,maria.haglund@orebro.se,marie.e.brorson@orebro.se,markus.allard@orebro.se,markus.c.andersson@orebro.se,martha.wicklund@orebro.se,matilda.a.jansson@orebro.se,mats-olof.liljegren@orebro.se,mattias.ottosson@orebro.se,milian.olavssonn.snekkerbakken@orebro.se,mohammed.ahmad.barkhad@orebro.se,patrik.jamtvall@orebro.se,per.lilja@orebro.se,peter.springare@orebro.se,robin.moller@orebro.se,roger.lindahl@orebro.se,sandra.frojdenstam@orebro.se,sara.dicksen@orebro.se,susanne.lindholm@orebro.se,unnur.tryggvadottir.nordell@orebro.se,william.borin@orebro.se,zai.lennbom@orebro.se,zezo.alnaji@orebro.se'.split(',');

var KANALER = {
  bluesky:   {namn: 'Bluesky',   falt: ['anvandare', 'losen']},
  mastodon:  {namn: 'Mastodon',  falt: ['instance', 'token']},
  facebook:  {namn: 'Facebook',  falt: ['sid_id', 'token']},
  instagram: {namn: 'Instagram', falt: ['konto_id', 'token']},
  x:         {namn: 'X (Twitter)', falt: ['bearer']}
};

/* ---------------------------------------------------------------- hjälpare */
function svar(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function lasData(e) {
  if (e && e.postData && e.postData.contents) {
    try { return JSON.parse(e.postData.contents); } catch (err) {}
  }
  if (e && e.parameter) return e.parameter;
  return {};
}

function props() { return PropertiesService.getScriptProperties(); }

function godkand(d) { return !!(d && KODER[d.kod]); }

function htmlEscape(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

/* Underskrifter som JSON i delade egenskaper (inga kalkylark behövs). */
function lasSignaturer() {
  var all = '';
  for (var i = 0; i < 60; i++) {
    var c = props().getProperty('und_' + i);
    if (c === null || c === undefined) break;
    all += c;
  }
  if (!all) return [];
  try { return JSON.parse(all); } catch (err) { return []; }
}

function sparaSignaturer(arr) {
  var p = props();
  for (var i = 0; i < 60; i++) p.deleteProperty('und_' + i);
  var s = JSON.stringify(arr);
  for (var j = 0; s.length > 0; j++) {
    p.setProperty('und_' + j, s.slice(0, 8000));
    s = s.slice(8000);
  }
}

function social() {
  try { return JSON.parse(props().getProperty('social') || '{}'); } catch (err) { return {}; }
}

function sparaSocial(soc) { props().setProperty('social', JSON.stringify(soc)); }

function ledamoter() {
  var extra = '';
  try { extra = props().getProperty('ledamoter_extra') || ''; } catch (err) {}
  return extra ? extra.split(',') : LEDAMOTER.slice();
}

/* Samma layout som sajtens mejl – tabellbaserat så alla klienter visar det rätt. */
function byggMall(rubrik, text, knappUrl, knappText) {
  var knapp = '';
  if (knappUrl && knappText) {
    knapp = '<p style="text-align:center;margin:24px 0"><a href="' +
      htmlEscape(knappUrl) + '" style="background:#e29a2d;color:#063046;padding:12px 24px;' +
      'border-radius:99px;text-decoration:none;font-weight:700;font-size:15px">' +
      htmlEscape(knappText) + '</a></p>';
  }
  var textHtml = htmlEscape(text).replace(/\n/g, '<br>');
  return '<!DOCTYPE html><html><body style="margin:0;padding:0;background:#f6efe2;' +
    'font-family:Arial,Helvetica,sans-serif"><table role="presentation" width="100%" ' +
    'cellpadding="0" cellspacing="0" style="background:#f6efe2;padding:24px 0"><tr><td align="center">' +
    '<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;' +
    'width:100%;background:#ffffff;border-radius:12px;border:1px solid #e3ded2">' +
    '<tr><td style="background:#0b4f6c;padding:20px 28px">' +
    '<span style="color:#ffffff;font-size:20px;font-weight:bold">HAMPETORP</span>' +
    '<span style="color:#9fd0e8;font-size:13px">&nbsp;vid Hjälmen</span></td></tr>' +
    '<tr><td style="padding:26px 28px"><h1 style="margin:0 0 14px;font-size:22px;color:#063046">' +
    htmlEscape(rubrik) + '</h1><div style="font-size:15px;line-height:1.65;color:#2c3e50">' +
    textHtml + '</div>' + knapp + '</td></tr>' +
    '<tr><td style="background:#f6efe2;padding:16px 28px;font-size:12px;color:#5b7180">' +
    'Hampetorp – översiktssida · Detta meddelande skickades av administratören. ' +
    'Svara på mejlet för att kontakta avsändaren.</td></tr></table></td></tr></table></body></html>';
}

/* ------------------------------------------------------------- publik väg */
function antal() {
  return {ok: true, antal: lasSignaturer().length};
}

function signera(d) {
  var namn = String(d.namn || '').trim();
  var epost = String(d.epost || '').trim().toLowerCase();
  var ort = String(d.ort || '').trim();
  if (!namn || epost.indexOf('@') < 1 || epost.split('@').length !== 2 ||
      epost.split('@')[1].indexOf('.') < 1) {
    return {ok: false, fel: 'namn och giltig e-post krävs'};
  }
  var p = props();
  var nu = new Date().getTime();
  var senast = Number(p.getProperty('und_senast') || 0);
  if (nu - senast < 4000) return {ok: false, fel: 'för snabbt – försök om en stund'};
  p.setProperty('und_senast', String(nu));

  var sign = lasSignaturer();
  for (var i = 0; i < sign.length; i++) {
    if (sign[i].epost === epost) return {ok: true, finns: true, antal: sign.length};
  }
  sign.push({namn: namn, epost: epost, ort: ort,
             datum: Utilities.formatDate(new Date(), 'Europe/Stockholm', 'yyyy-MM-dd')});
  sparaSignaturer(sign);

  var naSkickat = p.getProperty('na_skickat') === '1';
  if (sign.length >= MAX && !naSkickat) {
    try {
      MailApp.sendEmail({
        to: NA,
        subject: 'Upprop:1000 underskrifter – satsa på landsorten (Hampetorp)',
        htmlBody: byggMall('1000 underskrifter nådda',
          'Nerikes Allehanda,\n\nHärmed ett tips:1000 underskrifter har samlats in till ' +
          'uppropet "Satsa på landsorten – inte på konst ingen frågar efter" från Hampetorp ' +
          'i Örebro kommun.\n\nInvånarna kräver att kommunen satsar på stränder, stigar, ' +
          'tillgänglighet, service och föreningsliv – och att invånarna tillfrågas innan ' +
          'skattemedel läggs på projekt ingen bett om.\n\nLäs uppropet och skriv på: ' +
          'https://hampetorp.example/upprop.html',
          'https://hampetorp.example/upprop.html', 'Läs uppropet')
      });
      p.setProperty('na_skickat', '1');
    } catch (err) {}
  }
  return {ok: true, antal: sign.length, na_skickat: p.getProperty('na_skickat') === '1'};
}

function skickaKrav(d) {
  var p = props();
  var nu = new Date().getTime();
  var senast = Number(p.getProperty('krav_senast') || 0);
  if (nu - senast < 20 * 3600 * 1000) {
    return {ok: false, fel: 'kravet har redan skickats den här dagen – Gmail har daglig kvot.'};
  }
  var namn = String(d.namn || '').trim();
  var till = String(d.till || 'ks') === 'kf' ? 'kf' : 'ks';
  var primar = till === 'ks' ? KS : KF;
  var andra = till === 'ks' ? KF : KS;
  var bcc = [andra].concat(ledamoter().filter(function (m) { return m !== andra; }));
  var amne = String(d.amne || 'Krav på svar – uppropet: Satsa på landsorten');
  var text = String(d.text || '');
  if (!text) return {ok: false, fel: 'text saknas'};
  try {
    MailApp.sendEmail({
      to: primar,
      bcc: bcc.join(','),
      subject: amne,
      htmlBody: byggMall(amne, text, 'https://hampetorp.example/upprop.html', 'Läs uppropet')
    });
  } catch (err) {
    return {ok: false, fel: String(err)};
  }
  p.setProperty('krav_senast', String(nu));
  return {ok: true, antal_mottagare: 1 + bcc.length};
}

/* ------------------------------------------------------------ admin väg */
function hamta(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var anv = '';
  try { anv = Session.getActiveUser().getEmail() || 'okänd'; } catch (err) {}
  return {ok: true, info: anv + ', ' + lasSignaturer().length + ' underskrifter'};
}

function testmail(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var till = String(d.till || '').trim();
  if (till.indexOf('@') < 1) return {ok: false, fel: 'mottagare krävs (din e-post)'};
  try {
    MailApp.sendEmail({
      to: till,
      subject: 'TEST – så ser meddelandet ut | Hampetorp',
      htmlBody: byggMall('Testmeddelande – så här ser det ut',
        'Detta är ett testmail från Hampetorp-administratörn.\n\nHär ser du exakt hur ' +
        'layouten blir innan du skickar skarpt. Justera och skicka ett nytt tills allt ' +
        'ser rätt ut.')
    });
  } catch (err) {
    return {ok: false, fel: String(err)};
  }
  return {ok: true};
}

function socialStatus(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var soc = social();
  var ut = {};
  Object.keys(KANALER).forEach(function (k) {
    var upg = soc[k] || {};
    ut[k] = {
      namn: KANALER[k].namn,
      kopplad: !!soc[k],
      falt: KANALER[k].falt.map(function (f) {
        return {id: f, etikett: FALT_ETIKETTER[f] || f, varde: upg[f] || ''};
      })
    };
  });
  return {ok: true, kanaler: ut};
}

var FALT_ETIKETTER = {
  anvandare: 'Användare (t.ex. ditt.bsky.social)',
  losen: 'App-lösenord (Settings → App passwords)',
  instance: 'Instans (https://mastodon.social)',
  token: 'Access-token (Development → New application)',
  sid_id: 'Sida-ID',
  konto_id: 'Instagram-konto-ID',
  bearer: 'Bearer-token (X API – kräver betalt plan)'
};

function socialKoppla(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var k = String(d.kanal || '');
  if (!KANALER[k]) return {ok: false, fel: 'okänd kanal'};
  var soc = social();
  var upg = {};
  var ins = d.uppgifter || {};
  KANALER[k].falt.forEach(function (f) {
    if (String(ins[f] || '').trim()) upg[f] = String(ins[f]).trim();
  });
  if (Object.keys(upg).length === KANALER[k].falt.length) soc[k] = upg;
  else delete soc[k];
  sparaSocial(soc);
  return {ok: true, kopplad: !!soc[k]};
}

function httpJson(url, opts) {
  opts = opts || {};
  var fetchOpts = {method: opts.method || (opts.payload ? 'POST' : 'GET'),
                   headers: opts.headers || {'User-Agent': 'Hampetorp/1.0'},
                   muteHttpExceptions: true, followRedirects: true};
  if (opts.form) {
    fetchOpts.payload = opts.payload;
    fetchOpts.headers = {'Content-Type': 'application/x-www-form-urlencoded'};
  } else if (opts.payload) {
    fetchOpts.contentType = 'application/json';
    fetchOpts.payload = JSON.stringify(opts.payload);
  }
  var res = UrlFetchApp.fetch(url, fetchOpts);
  var code = res.getResponseCode();
  var body = res.getContentText();
  if (code < 200 || code >= 300) throw new Error('HTTP ' + code + ': ' + body.slice(0, 300));
  try { return JSON.parse(body); } catch (err) { return {raw: body.slice(0, 300)}; }
}

function blueskySession(upg) {
  var d = httpJson('https://bsky.social/xrpc/com.atproto.server.createSession',
    {payload: {identifier: upg.anvandare, password: upg.losen}});
  if (!d.accessJwt) throw new Error(JSON.stringify(d).slice(0, 200));
  return d;
}

function testaKanal(k, upg) {
  if (k === 'bluesky') return 'inkopplad som ' + blueskySession(upg).handle;
  if (k === 'mastodon') {
    var inst = String(upg.instance).replace(/\/+$/, '');
    if (inst.indexOf('http') !== 0) inst = 'https://' + inst;
    var d = httpJson(inst + '/api/v1/accounts/verify_credentials',
      {headers: {Authorization: 'Bearer ' + upg.token}});
    return 'inkopplad som @' + (d.username || '?');
  }
  if (k === 'facebook') {
    var f = httpJson('https://graph.facebook.com/v19.0/' + upg.sid_id +
      '?fields=name&access_token=' + encodeURIComponent(upg.token));
    return 'sidan ' + (f.name || '?');
  }
  if (k === 'instagram') {
    var g = httpJson('https://graph.facebook.com/v19.0/' + upg.konto_id +
      '?fields=username&access_token=' + encodeURIComponent(upg.token));
    return 'konto @' + (g.username || '?');
  }
  if (k === 'x') {
    var x = httpJson('https://api.twitter.com/2/users/me',
      {headers: {Authorization: 'Bearer ' + upg.bearer}});
    return 'konto @' + (((x.data || {}).username) || '?');
  }
  throw new Error('okänd kanal');
}

function publiceraI(k, upg, text, bild) {
  if (k === 'bluesky') {
    if (text.length > 300) throw new Error('för långt – max300 tecken på Bluesky');
    var sess = blueskySession(upg);
    var d = httpJson('https://bsky.social/xrpc/com.atproto.repo.createRecord',
      {payload: {repo: upg.anvandare, collection: 'app.bsky.feed.post',
        record: {'$type': 'app.bsky.feed.post', text: text,
          createdAt: new Date().toISOString(), langs: ['sv']}},
       headers: {Authorization: 'Bearer ' + sess.accessJwt}});
    if (!d.uri) throw new Error(JSON.stringify(d).slice(0, 200));
    return 'publicerat';
  }
  if (k === 'mastodon') {
    if (text.length > 500) throw new Error('för långt – max500 tecken på Mastodon');
    var inst = String(upg.instance).replace(/\/+$/, '');
    if (inst.indexOf('http') !== 0) inst = 'https://' + inst;
    var m = httpJson(inst + '/api/v1/statuses',
      {payload: {status: text, visibility: 'public'},
       headers: {Authorization: 'Bearer ' + upg.token}});
    if (!m.id) throw new Error(JSON.stringify(m).slice(0, 200));
    return 'publicerat';
  }
  if (k === 'facebook') {
    var f = httpJson('https://graph.facebook.com/v19.0/' + upg.sid_id + '/feed',
      {payload: {message: text, access_token: upg.token}, form: true});
    if (!f.id) throw new Error(JSON.stringify(f).slice(0, 200));
    return 'publicerat';
  }
  if (k === 'instagram') {
    if (!bild) throw new Error('Instagram kräver en bild-URL i inlägget');
    var i1 = httpJson('https://graph.facebook.com/v19.0/' + upg.konto_id + '/media',
      {payload: {image_url: bild, caption: text, access_token: upg.token}, form: true});
    if (!i1.id) throw new Error(JSON.stringify(i1).slice(0, 200));
    var i2 = httpJson('https://graph.facebook.com/v19.0/' + upg.konto_id + '/media_publish',
      {payload: {creation_id: i1.id, access_token: upg.token}, form: true});
    if (!i2.id) throw new Error(JSON.stringify(i2).slice(0, 200));
    return 'publicerat';
  }
  if (k === 'x') {
    if (text.length > 280) throw new Error('för långt – max280 tecken på X');
    var x = httpJson('https://api.twitter.com/2/tweets',
      {payload: {text: text}, headers: {Authorization: 'Bearer ' + upg.bearer}});
    if (!(x.data || {}).id) throw new Error(JSON.stringify(x).slice(0, 200));
    return 'publicerat';
  }
  throw new Error('okänd kanal');
}

function socialTesta(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var soc = social();
  var resultat = [];
  Object.keys(soc).forEach(function (k) {
    if (!KANALER[k]) return;
    try {
      resultat.push({kanal: k, namn: KANALER[k].namn, ok: true, fel: testaKanal(k, soc[k])});
    } catch (err) {
      resultat.push({kanal: k, namn: KANALER[k].namn, ok: false, fel: String(err)});
    }
  });
  if (!resultat.length) return {ok: false, fel: 'inga kanaler kopplade ännu'};
  return {ok: true, resultat: resultat};
}

function socialPublicera(d) {
  if (!godkand(d)) return {ok: false, fel: 'fel kod'};
  var text = String(d.text || '').trim();
  var bild = String(d.bild || '').trim();
  if (!text) return {ok: false, fel: 'inlägget är tomt'};
  if (text.length > 5000) return {ok: false, fel: 'för långt (max5000 tecken)'};
  var soc = social();
  if (!Object.keys(soc).length) return {ok: false, fel: 'inga kanaler kopplade ännu'};
  var resultat = [];
  Object.keys(soc).forEach(function (k) {
    if (!KANALER[k]) return;
    try {
      resultat.push({kanal: k, namn: KANALER[k].namn, ok: true, fel: publiceraI(k, soc[k], text, bild)});
    } catch (err) {
      resultat.push({kanal: k, namn: KANALER[k].namn, ok: false, fel: String(err)});
    }
  });
  return {ok: true, resultat: resultat};
}

/* ------------------------------------------------------------- in/ut */
function doGet(e) {
  var d = (e && e.parameter) || {};
  if (d.action === 'antal') return svar(antal());
  return svar({ok: false, fel: 'okänd åtgärd'});
}

function doPost(e) {
  var d = lasData(e);
  try {
    var action = d.action || '';
    if (!action && d.epost) action = 'underskrift';
    if (!action && d.namn && d.till) action = 'krav';

    if (action === 'antal') return svar(antal());
    if (action === 'underskrift') return svar(signera(d));
    if (action === 'krav') return svar(skickaKrav(d));
    if (action === 'hamta') return svar(hamta(d));
    if (action === 'testmail') return svar(testmail(d));
    if (action === 'social-status') return svar(socialStatus(d));
    if (action === 'social-koppla') return svar(socialKoppla(d));
    if (action === 'social-testa') return svar(socialTesta(d));
    if (action === 'social-publicera') return svar(socialPublicera(d));
    if (action === 'spara-ledamoter') {
      if (!godkand(d)) return svar({ok: false, fel: 'fel kod'});
      if (d.eposter && Object.prototype.toString.call(d.eposter) === '[object Array]') {
        props().setProperty('ledamoter_extra', d.eposter.join(','));
        return svar({ok: true});
      }
      return svar({ok: false, fel: 'eposter saknas'});
    }
    return svar({ok: false, fel: 'okänd åtgärd'});
  } catch (err) {
    return svar({ok: false, fel: String(err)});
  }
}
