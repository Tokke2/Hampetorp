/**
 * HAMPETORP – allt backend i ren JavaScript (Google Apps Script).0 kr.
 * Innehåller: global uppropsräknare, automatiska politiker- och presstips,
 * adminbegränsade testmejl och sociala medier. Manuella politikermejl är avstängda.
 *
 * Deploy: se LÄS-MIG.md – klistra in webb-appens URL i adminpanelen efteråt.
 *
 * Publikt:   GET  ?action=antal
 *            POST {action:'underskrift', namn, epost, ort}
 *            POST {action:'krav'} – avvisas; manuella politikermejl är avstängda
 * Admin setup/login/change/reset are backed by Script Properties; no shared password
 * or credential is embedded in this public source file.
 */
var BACKEND_VERSION = 'admin-robot-log-v21-email-opt-in-public';
var NA = 'nyhet@na.se';
var NA_FIRST_THRESHOLD = 1000;
var NA_REPEAT_INTERVAL = 500;
var KS = 'kommunstyrelsen@orebro.se';
var KF = 'kommun@orebro.se';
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

function hashSecret(value, salt) {
  var bytes = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256,
    String(salt) + '|' + String(value), Utilities.Charset.UTF_8);
  return Utilities.base64Encode(bytes);
}

function validPassword(p) {
  return typeof p === 'string' && p.length >= 16 && p.length <= 256;
}

var PASSWORD_ROTATION_DAYS = 60;

function passwordDue() {
  var changed = Number(props().getProperty('admin_password_changed') || 0);
  return !changed || new Date().getTime() - changed >= PASSWORD_ROTATION_DAYS * 24 * 60 * 60 * 1000;
}

function sessionValid(d, allowRotation) {
  if (!d || !d.token) return false;
  var p = props();
  var expected = p.getProperty('admin_session_hash') || '';
  var expiry = Number(p.getProperty('admin_session_expiry') || 0);
  if (!expected || !expiry || expiry < new Date().getTime() ||
      hashSecret(d.token, 'session') !== expected) return false;
  return allowRotation || !passwordDue();
}

function externalEmailsEnabled() {
  return props().getProperty('EXTERNAL_EMAILS_ENABLED') === 'true';
}

function adminMailMode(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
  return {ok: true, externalEnabled: externalEmailsEnabled()};
}

function adminSetMailMode(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
  if (typeof d.enabled !== 'boolean') return {ok: false, fel: 'ogiltigt mejlläge'};
  var wasEnabled = externalEmailsEnabled();
  if (d.enabled) {
    props().setProperty('EXTERNAL_EMAILS_ENABLED', 'true');
    // Start from the current count when enabling; never send a backlog of old milestones.
    if (!wasEnabled) {
      var current = lasSignaturer().length;
      props().setProperty('politiker_senast_niva', String(Math.floor(current / 500) * 500));
    }
  } else props().deleteProperty('EXTERNAL_EMAILS_ENABLED');
  return {ok: true, externalEnabled: externalEmailsEnabled()};
}

function notifyAdmin(subject, text) {
  // General admin notices follow the global fail-closed outbound-mail switch.
  if (!externalEmailsEnabled()) return false;
  var to = props().getProperty('admin_email') || '';
  if (!to) return false;
  MailApp.sendEmail({to: to, subject: subject, body: text});
  return true;
}

function notifyAdminSecurity(subject, text) {
  // Credential recovery is a transactional security message to the already
  // verified admin address. It never enables campaign or other external mail.
  var to = props().getProperty('admin_email') || '';
  if (!to) return false;
  MailApp.sendEmail({to: to, subject: subject, body: text});
  return true;
}

// Temporär engångsnyckel läggs i Script Properties och hashas sedan bort från klartext.
function configureRobotLogKey() {
  var p = props();
  var key = String(p.getProperty('ROBOT_LOG_SETUP_KEY') || '');
  if (key.length < 32) throw new Error('ROBOT_LOG_SETUP_KEY måste vara minst 32 tecken.');
  p.setProperty('robot_log_key_hash', hashSecret(key, 'robot-log'));
  p.deleteProperty('ROBOT_LOG_SETUP_KEY');
  return 'Robotens loggnyckel är konfigurerad; engångsvärdet har raderats.';
}

function adminRobotLogs(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
  var p = props(), entries = [];
  try { entries = JSON.parse(p.getProperty('robot_log_entries') || '[]'); } catch (err) {}
  return {ok: true, entries: entries, updatedAt: p.getProperty('robot_log_updated') || ''};
}

function ingestRobotLogs(d) {
  var p = props(), expected = p.getProperty('robot_log_key_hash') || '';
  var supplied = String(d.robotKey || '');
  if (!expected || !supplied || hashSecret(supplied, 'robot-log') !== expected) {
    return {ok: false, fel: 'robotlogg ej konfigurerad eller ogiltig nyckel'};
  }
  if (!d.entries || Object.prototype.toString.call(d.entries) !== '[object Array]') {
    return {ok: false, fel: 'loggrader saknas'};
  }
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return {ok: false, fel: 'loggen är upptagen – försök igen'};
  try {
    var old = [];
    try { old = JSON.parse(p.getProperty('robot_log_entries') || '[]'); } catch (err) {}
    var fresh = d.entries.filter(function (item) {
      return item && typeof item === 'object';
    }).slice(-25).map(function (item) {
      var level = String(item.level || '').toLowerCase();
      if (['info', 'varning', 'fel', 'fel-samlad'].indexOf(level) < 0) level = 'info';
      var text = String(item.text || '').replace(/[\r\n]/g, ' ').slice(0, 240)
        .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, '[e-post dold]')
        .replace(/(bearer\s+)\S+/gi, '$1[dolt]')
        .replace(/((?:token|password|losen|secret|key)[=:]\s*)[^\s&]+/gi, '$1[dolt]');
      return {timestamp: String(item.timestamp || '').slice(0, 40), level: level, text: text};
    }).filter(function (item) { return item.text; });
    var merged = old.concat(fresh).filter(function (item, index, all) {
      var signature = String(item.timestamp || '') + '|' + String(item.level || '') + '|' + String(item.text || '');
      return all.findIndex(function (candidate) {
        return String(candidate.timestamp || '') + '|' + String(candidate.level || '') + '|' + String(candidate.text || '') === signature;
      }) === index;
    }).slice(-40);
    var serialized = JSON.stringify(merged);
    while (Utilities.newBlob(serialized, 'application/json').getBytes().length > 7500 && merged.length > 1) {
      merged.shift(); serialized = JSON.stringify(merged);
    }
    p.setProperty('robot_log_entries', serialized);
    p.setProperty('robot_log_updated', new Date().toISOString());
    return {ok: true, count: fresh.length};
  } finally {
    lock.releaseLock();
  }
}

// Körs manuellt av skriptägaren en gång i Apps Script-editorn för att godkänna mejlbehörighet.
function authorizeAdminMail() {
  return MailApp.getRemainingDailyQuota();
}

function adminSetup(d) {
  var p = props();
  var setupKey = p.getProperty('ADMIN_SETUP_KEY') || '';
  var email = String(d.email || '').trim();
  var password = String(d.password || '');
  if (p.getProperty('admin_password_hash')) return {ok: false, fel: 'admin är redan initierad'};
  if (!setupKey || !d.setupKey || hashSecret(d.setupKey, 'setup') !== hashSecret(setupKey, 'setup')) {
    return {ok: false, fel: 'fel eller saknad installationsnyckel'};
  }
  if (!validPassword(password)) return {ok: false, fel: 'lösenordet måste vara minst 16 tecken'};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return {ok: false, fel: 'ange en giltig e-postadress'};
  var salt = Utilities.getUuid() + Utilities.getUuid();
  p.setProperties({admin_password_salt: salt, admin_password_hash: hashSecret(password, salt),
    admin_email: email, admin_password_changed: String(new Date().getTime())});
  p.deleteProperty('ADMIN_SETUP_KEY');
  var noticeSent = false;
  try { noticeSent = notifyAdmin('Adminlösenord har skapats | Hampetorp', 'Adminlösenordet skapades. Om det inte var du, öppna Apps Script och återställ åtkomsten omedelbart.'); } catch (err) {}
  return {ok: true, noticeSent: noticeSent, mailPaused: !externalEmailsEnabled()};
}

function adminLogin(d) {
  var p = props();
  var expected = p.getProperty('admin_password_hash') || '';
  var lockUntil = Number(p.getProperty('admin_login_lock_until') || 0);
  if (!expected) return {ok: false, setupRequired: true, fel: 'admin har inte konfigurerats'};
  if (lockUntil > new Date().getTime()) return {ok: false, fel: 'för många försök; försök igen om 15 minuter'};
  var salt = p.getProperty('admin_password_salt') || '';
  if (hashSecret(String(d.password || ''), salt) !== expected) {
    var failures = Number(p.getProperty('admin_login_failures') || 0) + 1;
    p.setProperty('admin_login_failures', String(failures));
    if (failures >= 5) {
      p.setProperty('admin_login_lock_until', String(new Date().getTime() + 15 * 60 * 1000));
      p.deleteProperty('admin_login_failures');
    }
    return {ok: false, fel: 'fel lösenord'};
  }
  p.deleteProperty('admin_login_failures');
  p.deleteProperty('admin_login_lock_until');
  var token = Utilities.getUuid() + Utilities.getUuid();
  var now = new Date().getTime();
  var expires = now + 8 * 60 * 60 * 1000;
  var changed = Number(p.getProperty('admin_password_changed') || now);
  expires = Math.min(expires, changed + 30 * 24 * 60 * 60 * 1000);
  p.setProperties({admin_session_hash: hashSecret(token, 'session'), admin_session_expiry: String(expires)});
  return {ok: true, token: token, rotationRequired: passwordDue(), email: p.getProperty('admin_email') || ''};
}

function adminChangePassword(d) {
  if (!sessionValid(d, true)) return {ok: false, fel: 'sessionen har gått ut; logga in igen'};
  var p = props();
  var salt = p.getProperty('admin_password_salt') || '';
  if (hashSecret(String(d.currentPassword || ''), salt) !== p.getProperty('admin_password_hash')) {
    return {ok: false, fel: 'nuvarande lösenord stämmer inte'};
  }
  var password = String(d.newPassword || '');
  if (!validPassword(password)) return {ok: false, fel: 'välj minst 16 tecken (gärna genererat i Bitwarden)'};
  if (password === String(d.currentPassword || '')) return {ok: false, fel: 'välj ett nytt lösenord'};
  var newSalt = Utilities.getUuid() + Utilities.getUuid();
  p.setProperties({admin_password_salt: newSalt, admin_password_hash: hashSecret(password, newSalt),
    admin_password_changed: String(new Date().getTime())});
  p.deleteProperty('admin_session_hash');
  p.deleteProperty('admin_session_expiry');
  var noticeSent = false;
  try { noticeSent = notifyAdmin('Adminlösenord ändrat | Hampetorp', 'Adminlösenordet ändrades. Om det inte var du, kontakta Google-kontots ägare och återställ administratörsåtkomsten.'); } catch (err) {}
  return {ok: true, noticeSent: noticeSent, mailPaused: !externalEmailsEnabled()};
}

function adminResetRequest() {
  var p = props();
  var now = new Date().getTime();
  var last = Number(p.getProperty('admin_reset_last_request') || 0);
  if (now - last < 10 * 60 * 1000) return {ok: true, sent: false, throttled: true};
  p.setProperty('admin_reset_last_request', String(now));
  var code = Utilities.getUuid().replace(/-/g, '').slice(0, 20).toUpperCase();
  var salt = Utilities.getUuid();
  p.setProperties({admin_reset_hash: hashSecret(code, salt), admin_reset_salt: salt,
    admin_reset_expiry: String(now + 15 * 60 * 1000), admin_reset_attempts: '0'});
  var sent = false;
  try { sent = notifyAdminSecurity('Återställningskod för Hampetorp-admin', 'En återställning begärdes. Koden gäller i 15 minuter:\n\n' + code + '\n\nOm du inte begärde detta, ignorera mejlet.'); } catch (err) {}
  return {ok: true, sent: sent};
}

function adminResetConfirm(d) {
  var p = props();
  var now = new Date().getTime();
  var expiry = Number(p.getProperty('admin_reset_expiry') || 0);
  var attempts = Number(p.getProperty('admin_reset_attempts') || 0) + 1;
  p.setProperty('admin_reset_attempts', String(attempts));
  if (attempts > 5 || !expiry || expiry < now ||
      hashSecret(String(d.code || '').toUpperCase(), p.getProperty('admin_reset_salt') || '') !== p.getProperty('admin_reset_hash')) {
    return {ok: false, fel: 'koden är felaktig eller har gått ut'};
  }
  var password = String(d.newPassword || '');
  if (!validPassword(password)) return {ok: false, fel: 'välj minst 16 tecken (gärna genererat i Bitwarden)'};
  var salt = Utilities.getUuid() + Utilities.getUuid();
  p.setProperties({admin_password_salt: salt, admin_password_hash: hashSecret(password, salt),
    admin_password_changed: String(now)});
  ['admin_reset_hash','admin_reset_salt','admin_reset_expiry','admin_reset_attempts',
   'admin_session_hash','admin_session_expiry'].forEach(function (k) { p.deleteProperty(k); });
  var noticeSent = false;
  try { noticeSent = notifyAdminSecurity('Adminlösenord återställt | Hampetorp', 'Adminlösenordet återställdes via mejlkod. Om det inte var du, kontrollera Google-kontot och Apps Script.'); } catch (err) {}
  return {ok: true, noticeSent: noticeSent};
}

function adminLogout(d) {
  if (!sessionValid(d, true)) return {ok: false};
  props().deleteProperty('admin_session_hash');
  props().deleteProperty('admin_session_expiry');
  return {ok: true};
}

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

function redaktionsMeddelande(redaktion, niva, total) {
  var url = 'https://tokke2.github.io/Hampetorp/upprop.html';
  var amne = 'Nyhetstips: Uppropet från Hampetorp når ' + niva + ' underskrifter – vill se plan för landsbygden';
  var rubrik = 'Nyhetstips: Hampetorpsuppropet når ' + niva + ' underskrifter';
  var text = 'Hej ' + redaktion + ',\n\n' +
    'Ett öppet upprop från Hampetorp vid Hjälmaren har nått ' + niva + ' underskrifter (aktuellt antal: ' + total + '). ' +
    'Milstolpen väcker en större fråga: vilka konkreta satsningar behövs för att landsbygden ska fungera i vardagen, ' +
    'och får de boende vara med och påverka?\n\n' +
    'Uppropet riktar sig till Örebro kommun. De undertecknande efterfrågar:\n' +
    '• En öppen plan med redovisade behov, åtgärder, ansvariga, tidsplan och kostnader.\n' +
    '• Prioritet för sådant som används varje dag: badplatser, stigar, tillgänglighet, belysning, vägar, ' +
    'kollektivtrafik, service och föreningsliv.\n' +
    '• Att boende och föreningar tillfrågas innan större satsningar beslutas, och att kommunen följer upp resultatet.\n\n' +
    'Det här är inte bara en fråga för Hampetorp. Vi menar att samma behov delas av de flesta landsbygdsorter. ' +
    'Uppropet är inte emot konst eller kultur, utan efterfrågar en rimlig balans och prioriteringar utifrån nytta, ' +
    'behov och invånarnas synpunkter.\n\n' +
    'En möjlig nyhetsvinkel är att låta boende beskriva vardagen och fråga kommunen hur den tänker svara på kraven. ' +
    'Vi svarar gärna på frågor om uppropet – svara på detta mejl.\n\n' +
    'Läs uppropet och se den aktuella räknaren: ' + url + '\n\nHampetorpsuppropet';
  return {amne: amne, rubrik: rubrik, text: text, url: url};
}
function naMeddelande(niva, total) {
  return redaktionsMeddelande('Nerikes Allehanda', niva, total);
}

function skickaPressTips(total) {
  if (!externalEmailsEnabled()) return [];
  var milstolpar = [
    {antal: 2500, redaktion: 'Aftonbladets redaktion', adress: 'tipsa@aftonbladet.se', nyckel: 'press_aftonbladet_2500_sent'},
    {antal: 3500, redaktion: 'Expressens redaktion', adress: 'tipsa@expressen.se', nyckel: 'press_expressen_3500_sent'},
    {antal: 5000, redaktion: 'P4 Örebros nyhetsredaktion', adress: 'nyheter.orebro@sverigesradio.se', nyckel: 'press_p4orebro_5000_sent'},
    {antal: 10000, redaktion: 'TV4 Nyheterna', adress: 'nyheterna@tv4.se', nyckel: 'press_tv4_10000_sent'},
    {antal: 10000, redaktion: 'SVT Nyheter Örebro', adress: 'orebro@svt.se', nyckel: 'press_svt_orebro_10000_sent'}
  ];
  var skickade = [];
  milstolpar.forEach(function (m) {
    if (total < m.antal || props().getProperty(m.nyckel) === '1') return;
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(5000)) return;
    try {
      var p = props();
      if (p.getProperty(m.nyckel) === '1') return;
      var mail = redaktionsMeddelande(m.redaktion, m.antal, total);
      MailApp.sendEmail({to: m.adress, subject: mail.amne,
        htmlBody: byggMall(mail.rubrik, mail.text, mail.url, 'Läs uppropet')});
      p.setProperty(m.nyckel, '1');
      skickade.push(m.redaktion);
    } catch (err) {
      // Keep this milestone eligible for retry on the next signature.
    } finally {
      lock.releaseLock();
    }
  });
  return skickade;
}
function skickaUppdateringNA(total) {
  if (!externalEmailsEnabled() || total < NA_FIRST_THRESHOLD) return 0;
  var niva = NA_FIRST_THRESHOLD + Math.floor((total - NA_FIRST_THRESHOLD) / NA_REPEAT_INTERVAL) * NA_REPEAT_INTERVAL;
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return 0;
  try {
    var p = props();
    var senast = Number(p.getProperty('na_senast_niva') || (p.getProperty('na_skickat') === '1' ? NA_FIRST_THRESHOLD : 0));
    if (niva <= senast) return 0;
    var mail = naMeddelande(niva, total);
    MailApp.sendEmail({
      to: NA,
      subject: mail.amne,
      htmlBody: byggMall(mail.rubrik, mail.text, mail.url, 'Läs uppropet')
    });
    p.setProperty('na_senast_niva', String(niva));
    return niva;
  } finally {
    lock.releaseLock();
  }
}

var FORSKNINGSKALLOR = [
  {namn: 'Örebro kommun', host: 'www.orebro.se', robots: 'https://www.orebro.se/robots.txt', sitemap: 'https://www.orebro.se/sitemap.xml'},
  {namn: 'Region Örebro län / Länstrafiken', host: 'www.regionorebrolan.se', robots: 'https://www.regionorebrolan.se/robots.txt', sitemap: 'https://www.regionorebrolan.se/sitemap.xml'},
  {namn: 'Citylinjen', host: 'citylinjen.regionorebrolan.se', robots: 'https://citylinjen.regionorebrolan.se/robots.txt', sitemap: 'https://citylinjen.regionorebrolan.se/sitemap.xml'},
  {namn: 'Nerikes Allehanda', host: 'na.se', rss: 'https://na.se/feeds/feed.xml'},
  {namn: 'SVT Nyheter Örebro', host: 'www.svt.se', robots: 'https://www.svt.se/robots.txt', sitemap: 'https://www.svt.se/sitemap.xml'},
  {namn: 'Sveriges Radio P4 Örebro', host: 'www.sverigesradio.se', robots: 'https://www.sverigesradio.se/robots.txt', sitemap: 'https://www.sverigesradio.se/sitemap.xml'}
];
var FORSKNINGSORD = /citylinjen|kollektivtrafik|landsbygd|landsorten|investering|budget|beslut|protokoll|buss|trafik|service|kostnad|upphandling|underhåll|väg|skola|kultur|konst/i;
var FORSKNINGSLOKALT = /hampetorp|hjälmaren|hjalmaren|vinön|vinon|örebro|orebro|närke|narke|citylinjen|länstrafiken|lanstrafiken/i;
var FORSKNINGSUTESLUTET = /\baskersund\w*/i;

function forskningsRelevans(source, title, summary, url) {
  var text = String(title || '') + ' ' + String(summary || '') + ' ' + String(url || '');
  if (FORSKNINGSUTESLUTET.test(text) || !FORSKNINGSORD.test(text)) return false;
  var arLokalMedia = source.host === 'na.se' || source.host === 'www.svt.se' ||
    source.host === 'www.sverigesradio.se';
  return !arLokalMedia || FORSKNINGSLOKALT.test(text);
}


function forskningsHost(url) {
  var m = String(url || '').match(/^https:\/\/([^/?#]+)/i);
  return m ? m[1].toLowerCase() : '';
}
function forskningsHostTillaten(url, host) {
  var actual = forskningsHost(url);
  var canonical = String(host || '').toLowerCase().replace(/^www\./, '');
  return actual === canonical || actual === 'www.' + canonical;
}
function forskningsHamta(url, host) {
  if (!url || !forskningsHostTillaten(url, host)) return '';
  try {
    var r = UrlFetchApp.fetch(url, {muteHttpExceptions: true, followRedirects: false,
      headers: {'User-Agent': 'Hampetorp-Upprop/1.0'}});
    var code = r.getResponseCode();
    if (code >= 300 && code < 400) {
      var headers = r.getHeaders() || {};
      var redirect = headers.Location || headers.location || '';
      if (redirect && redirect.charAt(0) === '/') {
        var origin = String(url).match(/^(https:\/\/[^/]+)/);
        redirect = origin ? origin[1] + redirect : '';
      }
      if (!redirect || !forskningsHostTillaten(redirect, host)) return '';
      r = UrlFetchApp.fetch(redirect, {muteHttpExceptions: true, followRedirects: false,
        headers: {'User-Agent': 'Hampetorp-Upprop/1.0'}});
    }
    if (r.getResponseCode() < 200 || r.getResponseCode() >= 300) return '';
    var body = r.getContentText();
    return body.length > 1200000 ? body.slice(0, 1200000) : body;
  } catch (err) { return ''; }
}
function forskningsRenText(v) {
  var named = {
    '&aring;': 'å', '&Aring;': 'Å', '&auml;': 'ä', '&Auml;': 'Ä',
    '&ouml;': 'ö', '&Ouml;': 'Ö', '&nbsp;': ' ', '&amp;': '&', '&quot;': '"',
    '&apos;': "'", '&lt;': '<', '&gt;': '>', '&ndash;': '–', '&mdash;': '—',
    '&rsquo;': '’', '&lsquo;': '‘', '&rdquo;': '”', '&ldquo;': '“',
    '&hellip;': '…', '&bull;': '•', '&middot;': '·', '&copy;': '©',
    '&reg;': '®', '&deg;': '°'
  };
  return String(v || '').replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&(?:Aring|aring|Auml|auml|Ouml|ouml|nbsp|amp|quot|apos|lt|gt|ndash|mdash|rsquo|lsquo|rdquo|ldquo|hellip|bull|middot|copy|reg|deg);/g,
      function (entity) { return Object.prototype.hasOwnProperty.call(named, entity) ? named[entity] : entity; })
    .replace(/&#(x[0-9a-f]{1,6}|[0-9]{1,7});?/gi, function (entity, digits) {
      var code = /^x/i.test(digits) ? parseInt(digits.slice(1), 16) : parseInt(digits, 10);
      if (!isFinite(code) || code < 0 || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF)) return entity;
      if (code <= 0xFFFF) return String.fromCharCode(code);
      code -= 0x10000;
      return String.fromCharCode(0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF));
    })
    .replace(/\s+/g, ' ').trim();
}
function forskningsTag(text, tag) {
  var re = new RegExp('<' + tag + '(?:\\s[^>]*)?>([\\s\\S]*?)<\\/' + tag + '>', 'i');
  var m = String(text || '').match(re);
  return m ? forskningsRenText(m[1]) : '';
}
function forskningsDatum(value) {
  value = String(value || '').trim();
  var iso = value.match(/^(\d{4}-\d{2}-\d{2})/);
  if (iso) return iso[1];
  var d = value ? new Date(value) : null;
  return d && !isNaN(d.getTime()) ? Utilities.formatDate(d, 'Europe/Stockholm', 'yyyy-MM-dd') : '';
}
function forskningsMeta(page, attrName, wanted) {
  var metas = String(page || '').match(/<meta\b[^>]*>/gi) || [];
  var attrRe = attrName === 'property' ? /\bproperty\s*=\s*["']([^"']+)/i : /\bname\s*=\s*["']([^"']+)/i;
  for (var i = 0; i < metas.length; i++) {
    var key = (metas[i].match(attrRe) || [])[1] || '';
    if (key.toLowerCase() !== wanted.toLowerCase()) continue;
    return (metas[i].match(/\bcontent\s*=\s*["']([^"']*)/i) || [])[1] || '';
  }
  return '';
}
function forskningsSitemaps(source) {
  var robots = forskningsHamta(source.robots, source.host);
  var maps = [], re = /^\s*Sitemap:\s*(https:\/\/[^\s#]+)/gim, m;
  while ((m = re.exec(robots)) && maps.length < 2) {
    if (forskningsHostTillaten(m[1], source.host)) maps.push(m[1]);
  }
  if (!maps.length) maps.push(source.sitemap);
  return maps;
}
function forskningsFranSitemap(source) {
  var output = [], maps = forskningsSitemaps(source);
  maps.forEach(function (mapUrl) {
    var xml = forskningsHamta(mapUrl, source.host);
    if (!xml) return;
    var nested = [], idx = /<sitemap\b[^>]*>([\s\S]*?)<\/sitemap>/gi, match;
    if (/sitemapindex/i.test(xml.slice(0, 800))) {
      while ((match = idx.exec(xml)) && nested.length < 3) {
        var nestedUrl = forskningsTag(match[1], 'loc');
        if (forskningsHostTillaten(nestedUrl, source.host) && /news|post|page|article|content|sitemap/i.test(nestedUrl)) nested.push(nestedUrl);
      }
    } else {
      var rows = /<url\b[^>]*>([\s\S]*?)<\/url>/gi, row, scanned = 0;
      while ((row = rows.exec(xml)) && scanned < 400) {
        scanned++;
        var loc = forskningsTag(row[1], 'loc');
        var date = forskningsDatum(forskningsTag(row[1], 'lastmod'));
        if (forskningsHostTillaten(loc, source.host) && FORSKNINGSORD.test(loc) && date && forskningsDatumAktuellt(date)) {
          output.push({url: loc, datum: date});
        }
      }
    }
    nested.forEach(function (nestedUrl) {
      var sub = forskningsHamta(nestedUrl, source.host);
      var subRows = /<url\b[^>]*>([\s\S]*?)<\/url>/gi, row, scanned = 0;
      while ((row = subRows.exec(sub)) && scanned < 400) {
        scanned++;
        var loc = forskningsTag(row[1], 'loc');
        var date = forskningsDatum(forskningsTag(row[1], 'lastmod'));
        if (forskningsHostTillaten(loc, source.host) && FORSKNINGSORD.test(loc) && date && forskningsDatumAktuellt(date)) {
          output.push({url: loc, datum: date});
        }
      }
    });
  });
  var seen = {};
  output = output.filter(function (row) {
    if (seen[row.url]) return false;
    seen[row.url] = true;
    return true;
  });
  output.sort(function (a, b) { return b.datum.localeCompare(a.datum); });
  return output.slice(0, 12);
}
function dagarSedan(iso) {
  var d = new Date(String(iso) + 'T00:00:00Z');
  return isNaN(d.getTime()) ? 9999 : Math.floor((Date.now() - d.getTime()) / 86400000);
}
function forskningsDatumAktuellt(iso) {
  var age = dagarSedan(iso);
  return age >= 0 && age <= 120;
}
function forskningsSida(source, row) {
  var page = forskningsHamta(row.url, source.host);
  if (!page) return null;
  var title = forskningsRenText(forskningsMeta(page, 'property', 'og:title') || forskningsTag(page, 'title'));
  var summary = forskningsRenText(forskningsMeta(page, 'property', 'og:description') || forskningsMeta(page, 'name', 'description'));
  var date = forskningsDatum(forskningsMeta(page, 'property', 'article:published_time') ||
    forskningsMeta(page, 'name', 'date') || row.datum);
  if (!title || !date || !forskningsDatumAktuellt(date) ||
      !forskningsRelevans(source, title, summary, row.url)) return null;
  return {kalla: source.namn, rubrik: title.slice(0, 160), datum: date,
    sammanfattning: summary.slice(0, 260), url: row.url};
}
function forskningsPost(source, title, summary, url, dateValue) {
  dateValue = forskningsDatum(dateValue);
  if (!forskningsHostTillaten(url, source.host) || !dateValue ||
      !forskningsDatumAktuellt(dateValue) || !forskningsRelevans(source, title, summary, url)) return null;
  return {kalla: source.namn, rubrik: String(title).slice(0, 160), datum: dateValue,
    sammanfattning: String(summary || '').slice(0, 260), url: url};
}
function forskningsFranRss(source) {
  var xml = forskningsHamta(source.rss, source.host), out = [];
  var re = /<item\b[^>]*>([\s\S]*?)<\/item>/gi, m;
  while ((m = re.exec(xml)) && out.length < 5) {
    var item = m[1], url = forskningsTag(item, 'link');
    var post = forskningsPost(source, forskningsTag(item, 'title'), forskningsTag(item, 'description'),
      url, forskningsTag(item, 'pubDate') || forskningsTag(item, 'published') || forskningsTag(item, 'updated'));
    if (post) out.push(post);
  }
  if (out.length) return out;
  var entries = /<entry\b[^>]*>([\s\S]*?)<\/entry>/gi, entry;
  while ((entry = entries.exec(xml)) && out.length < 5) {
    var body = entry[1], links = body.match(/<link\b[^>]*>/gi) || [], url = '';
    for (var i = 0; i < links.length; i++) {
      var link = links[i], rel = (link.match(/\brel\s*=\s*["']([^"']+)/i) || [])[1] || 'alternate';
      if (rel === 'alternate' || rel === 'http://www.iana.org/assignments/relation/alternate') {
        url = (link.match(/\bhref\s*=\s*["']([^"']+)/i) || [])[1] || '';
        if (url) break;
      }
    }
    var summary = forskningsTag(body, 'summary') || forskningsTag(body, 'content');
    var date = forskningsTag(body, 'published') || forskningsTag(body, 'updated');
    var post = forskningsPost(source, forskningsTag(body, 'title'), summary, url, date);
    if (post) out.push(post);
  }
  return out;
}
function hamtaNyaKallor() {
  // Versioned cache avoids reusing results gathered before the Askersund/locality filters.
  var cache = props().getProperty('politiker_research_cache_v12');
  var cacheTime = Number(props().getProperty('politiker_research_cache_time_v12') || 0);
  if (cache && new Date().getTime() - cacheTime < 6 * 3600 * 1000) {
    try { return JSON.parse(cache); } catch (err) {}
  }
  var found = [];
  FORSKNINGSKALLOR.forEach(function (source) {
    try {
      if (source.rss) found = found.concat(forskningsFranRss(source));
      else forskningsFranSitemap(source).slice(0, 3).forEach(function (row) {
        var item = forskningsSida(source, row);
        if (item) found.push(item);
      });
    } catch (err) {}
  });
  var seen = {};
  found = found.filter(function (item) {
    if (seen[item.url]) return false;
    seen[item.url] = true;
    return true;
  });
  found.sort(function (a, b) { return b.datum.localeCompare(a.datum); });
  found = found.slice(0, 4);
  props().setProperties({politiker_research_cache_v12: JSON.stringify(found),
    politiker_research_cache_time_v12: String(new Date().getTime())});
  return found;
}

function politikerMeddelande(niva, total) {
  var url = 'https://tokke2.github.io/Hampetorp/upprop.html';
  var nivaText = String(niva).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  var totalText = String(total).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  var amne = 'Hampetorpsuppropet: ' + totalText + ' underskrifter (milstolpe ' + nivaText + ') – önskemål om besked från kommunen';
  var rubrik = 'Uppropet har nått ' + nivaText + ' underskrifter';
  var text = 'Till Örebro kommuns politiska företrädare,\n\n' +
    'Uppropet har nått milstolpen ' + nivaText + ' underskrifter. Aktuellt antal vid utskicket: ' + totalText + ' underskrifter. ' +
    'Vi ber er att ta del av uppropet och återkomma med kommunens besked om hur behoven i Hampetorp och ' +
    'övriga landsbygden ska hanteras.\n\n' +
    'Uppropet efterfrågar en öppen plan med konkreta åtgärder, ansvariga, tidsplan och kostnader, samt att ' +
    'boende och föreningar får möjlighet att påverka innan större satsningar beslutas. Det gäller bland annat ' +
    'badplatser, stigar, tillgänglighet, belysning, vägar, kollektivtrafik, service och föreningsliv.\n\n' +
    'Vi vill också att kommunen redovisar beslutsunderlag och efterfrågan för större satsningar, till exempel Citylinjen: ' +
    'vilket behov ska satsningen lösa, hur har invånarnas efterfrågan undersökts, vad är den totala kostnaden och ' +
    'hur har finansiering, alternativ och löpande drift vägts mot vardagsnära behov i landsbygden?\n\n' +
    'El- och drivmedelspriser beslutas inte av kommunen, men slår hårt mot hushåll som behöver bil när ' +
    'kollektivtrafiken inte räcker till. Hur väger kommunen och regionen in hushållens vardagskostnader ' +
    'när de planerar kollektivtrafik, service och andra investeringar? Vilka realistiska alternativ kan ' +
    'minska bilberoendet för boende på landsbygden?\n\n' +
    'Uppropet och den aktuella räknaren finns här: ' + url;
  var underlag = hamtaNyaKallor();
  if (underlag.length) {
    text += '\n\nAktuella publiceringar från bevakade källor (rubrik, datum och källa):\n' +
      underlag.map(function (item) {
        return '• ' + item.kalla + ' — ' + item.rubrik + ' (' + item.datum + ')' +
          (item.sammanfattning ? '\n  ' + item.sammanfattning : '') + '\n  ' + item.url;
      }).join('\n');
  }
  text += '\n\nHampetorpsuppropet';
  return {amne: amne, rubrik: rubrik, text: text, url: url};
}

function skickaPolitikerUppdatering(total) {
  if (!externalEmailsEnabled()) return 0;
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return 0;
  try {
    var p = props();
    var sparadNiva = p.getProperty('politiker_senast_niva');
    if (sparadNiva === null) {
      // If this feature is deployed while already live, begin prospectively, not with old milestones.
      p.setProperty('politiker_senast_niva', String(Math.floor((total - 1) / 500) * 500));
      sparadNiva = p.getProperty('politiker_senast_niva');
    }
    var senast = Number(sparadNiva || 0);
    var niva = senast + 500;
    if (total < niva) return 0;
    var mail = politikerMeddelande(niva, total);
    var bcc = [KF].concat(ledamoter().filter(function (m) { return m !== KF && m !== KS; }));
    MailApp.sendEmail({to: KS, bcc: bcc.join(','), subject: mail.amne,
      htmlBody: byggMall(mail.rubrik, mail.text, mail.url, 'Läs uppropet')});
    p.setProperty('politiker_senast_niva', String(niva));
    return niva;
  } finally {
    lock.releaseLock();
  }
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
  var naNiva = 0;
  try { naNiva = skickaUppdateringNA(sign.length); } catch (err) {}
  try { skickaPressTips(sign.length); } catch (err) {}
  try { skickaPolitikerUppdatering(sign.length); } catch (err) {}

  return {ok: true, antal: sign.length, na_niva: naNiva};
}

function skickaKrav() {
  return {ok: false, fel: 'Manuella mejl till politikerna är avstängda. Endast testmejl till den registrerade adminadressen kan skickas manuellt.'};
}

/* ------------------------------------------------------------ admin väg */
function hamta(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
  var anv = '';
  try { anv = Session.getActiveUser().getEmail() || 'okänd'; } catch (err) {}
  return {ok: true, info: anv + ', ' + lasSignaturer().length + ' underskrifter',
    email: props().getProperty('admin_email') || '', version: BACKEND_VERSION};
}

function testmail(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
  var till = String(d.till || '').trim();
  var adminEmail = String(props().getProperty('admin_email') || '').trim();
  if (!adminEmail || till.toLowerCase() !== adminEmail.toLowerCase()) {
    return {ok: false, fel: 'testmejl får bara skickas till den registrerade administratörens e-postadress'};
  }
  var typ = String(d.typ || 'politiker');
  var amne, rubrik, text, url = 'https://tokke2.github.io/Hampetorp/upprop.html';
  if (typ === 'politiker') {
    var pol = politikerMeddelande(500, 500);
    amne = pol.amne; rubrik = pol.rubrik; text = pol.text; url = pol.url;
  } else if (typ === 'na') {
    var na = naMeddelande(NA_FIRST_THRESHOLD, NA_FIRST_THRESHOLD);
    amne = na.amne; rubrik = na.rubrik; text = na.text; url = na.url;
  } else if (typ === 'aftonbladet') {
    var ab = redaktionsMeddelande('Aftonbladets redaktion', 2500, 2500);
    amne = ab.amne; rubrik = ab.rubrik; text = ab.text; url = ab.url;
  } else if (typ === 'expressen') {
    var ex = redaktionsMeddelande('Expressens redaktion', 3500, 3500);
    amne = ex.amne; rubrik = ex.rubrik; text = ex.text; url = ex.url;
  } else if (typ === 'radio') {
    var p4 = redaktionsMeddelande('P4 Örebros nyhetsredaktion', 5000, 5000);
    amne = p4.amne; rubrik = p4.rubrik; text = p4.text; url = p4.url;
  } else if (typ === 'tv4') {
    var tv = redaktionsMeddelande('TV4 Nyheterna', 10000, 10000);
    amne = tv.amne; rubrik = tv.rubrik; text = tv.text; url = tv.url;
  } else if (typ === 'svt') {
    var svt = redaktionsMeddelande('SVT Nyheter Örebro', 10000, 10000);
    amne = svt.amne; rubrik = svt.rubrik; text = svt.text; url = svt.url;
  } else {
    return {ok: false, fel: 'okänd testmejlstyp'};
  }
  try {
    MailApp.sendEmail({
      to: till,
      subject: 'TEST – ' + amne,
      htmlBody: byggMall(rubrik, text, url, 'Läs uppropet')
    });
  } catch (err) {
    return {ok: false, fel: String(err)};
  }
  return {ok: true};
}
function socialStatus(d) {
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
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
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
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
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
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
  if (!sessionValid(d, false)) return {ok: false, fel: 'fel kod'};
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

/* ------------------------------------------ publika förfrågningar */
var PUBLIC_REQUEST_PREFIX = 'public_request_';
var PUBLIC_REQUEST_RATE_PREFIX = 'public_rate_request_';
var PUBLIC_REQUEST_MAX_RECORDS = 40;
var PUBLIC_REQUEST_TTL_MS = 7 * 24 * 60 * 60 * 1000;
var PUBLIC_REQUEST_TYPES = {
  formedling: 'Förmedling mellan privatpersoner', affar: 'Affär & uppdrag',
  bolag: 'Bolag & etablering', fastighet: 'Fastighet & mäkleri',
  samakning: 'Samåkning', annons: 'Annons', kopsalj: 'Köp & sälj',
  tjanst: 'Tips om tjänst', evenemang: 'Evenemang', annat: 'Annat'
};

function authorizePublicRequestExpiry() {
  ensurePublicRequestExpiryTrigger();
  MailApp.getRemainingDailyQuota();
  DriveApp.getRootFolder().getId();
  return 'Timvis rensning, utgångsmejl och lagring av annonsbilder är godkända.';
}

function ensurePublicRequestExpiryTrigger() {
  var triggers = ScriptApp.getProjectTriggers();
  var exists = triggers.some(function (trigger) {
    return trigger.getHandlerFunction() === 'expirePublicRequests';
  });
  if (!exists) ScriptApp.newTrigger('expirePublicRequests').timeBased().everyHours(1).create();
}

function validPublicPhone(phone) {
  var value = String(phone || '').trim();
  var digits = value.replace(/\D/g, '');
  return /^\+?[0-9][0-9() .-]{5,22}$/.test(value) && digits.length >= 7 && digits.length <= 15;
}

function publicRequestGet(id) {
  id = String(id || '');
  if (!/^[a-f0-9]{32}$/.test(id)) return {ok: false, fel: 'ogiltig länk'};
  var raw = props().getProperty(PUBLIC_REQUEST_PREFIX + id);
  if (!raw) return {ok: false, fel: 'förfrågan finns inte'};
  var record;
  try { record = JSON.parse(raw); } catch (err) { return {ok: false, fel: 'förfrågan finns inte'}; }
  if (Number(record.expiresAt) <= new Date().getTime()) return {ok: false, expired: true};
  var request = {
    typeLabel: String(record.typeLabel || ''), name: String(record.name || ''),
    place: String(record.place || ''), text: String(record.text || ''),
    phone: String(record.phone || ''),
    createdAt: record.createdAt, expiresAt: record.expiresAt
  };
  if (record.emailPublic === true) request.email = String(record.email || '');
  return {ok: true, request: request};
}

function postPublicRequest(d) {
  var type = String(d.type || '');
  var name = String(d.name || '').trim().slice(0, 80);
  var place = String(d.place || '').trim().slice(0, 100);
  var email = String(d.email || '').trim().toLowerCase();
  var phone = String(d.phone || '').trim();
  var emailPublic = d.emailPublic === true;
  var text = String(d.text || '').trim();
  if (String(d.website || '').trim()) return {ok: false, fel: 'publiceringen kunde inte godkännas'};
  if (!PUBLIC_REQUEST_TYPES[type]) return {ok: false, fel: 'okänd förfrågningstyp'};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) return {ok: false, fel: 'ange en giltig e-postadress'};
  if (!validPublicPhone(phone)) return {ok: false, fel: 'ange ett giltigt telefonnummer som visas offentligt'};
  if (!text || text.length > 2000) return {ok: false, fel: 'beskrivningen måste vara 1–2 000 tecken'};
  if (d.consent !== true) return {ok: false, fel: 'samtycke till offentlig publicering krävs'};
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return {ok: false, fel: 'tjänsten är upptagen – försök igen'};
  try {
    ensurePublicRequestExpiryTrigger();
    var p = props(), all = p.getProperties(), now = new Date().getTime(), active = 0;
    Object.keys(all).forEach(function (key) {
      if (key.indexOf(PUBLIC_REQUEST_PREFIX) !== 0) return;
      try {
        var existing = JSON.parse(all[key]);
        if (Number(existing.expiresAt) > now) active++;
        else if (!existing.email) p.deleteProperty(key);
      } catch (err) { p.deleteProperty(key); }
    });
    if (active >= PUBLIC_REQUEST_MAX_RECORDS) return {ok: false, fel: 'förfrågningstavlan är full just nu'};
    var rateKey = PUBLIC_REQUEST_RATE_PREFIX + Utilities.base64EncodeWebSafe(
      Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, email, Utilities.Charset.UTF_8)).replace(/=+$/, '');
    var lastPost = Number(p.getProperty(rateKey) || 0);
    if (now - lastPost < 24 * 60 * 60 * 1000) return {ok: false, fel: 'en förfrågan per e-postadress kan publiceras per dygn'};
    var id = Utilities.getUuid().replace(/-/g, '').toLowerCase();
    var record = {type: type, typeLabel: PUBLIC_REQUEST_TYPES[type], name: name, place: place,
      email: email, emailPublic: emailPublic, phone: phone, text: text, createdAt: new Date(now).toISOString(),
      expiresAt: now + PUBLIC_REQUEST_TTL_MS};
    var serialized = JSON.stringify(record);
    if (Utilities.newBlob(serialized, 'application/json').getBytes().length > 8000) {
      return {ok: false, fel: 'förfrågan är för lång'};
    }
    p.setProperty(PUBLIC_REQUEST_PREFIX + id, serialized);
    p.setProperty(rateKey, String(now));
    return {ok: true, id: id, expiresAt: record.expiresAt};
  } finally {
    lock.releaseLock();
  }
}

var PUBLIC_AD_PREFIX = 'public_ad_';
var PUBLIC_AD_RATE_PREFIX = 'public_rate_ad_';
var PUBLIC_AD_MESSAGE_RATE_PREFIX = 'public_rate_ad_message_';
var PUBLIC_AD_MAX_RECORDS = 40;
var PUBLIC_AD_TYPES = ['Bostäder & tomter', 'Fordon', 'Båtar & marin', 'Möbler & inredning',
  'Verktyg & maskiner', 'Elektronik', 'Barn & leksaker', 'Annat'];

function publicAdSummary(record) {
  var summary = {
    id: String(record.id || ''), title: String(record.title || ''),
    category: String(record.category || ''), intent: String(record.intent || 'Säljer'),
    price: String(record.price || ''), place: String(record.place || ''),
    name: String(record.name || ''), phone: String(record.phone || ''),
    description: String(record.description || ''),
    images: (record.images || []).map(function (image) { return String(image.url || ''); }),
    createdAt: record.createdAt, expiresAt: record.expiresAt
  };
  if (record.emailPublic === true) summary.email = String(record.email || '');
  return summary;
}

function publicAdsList() {
  var all = props().getProperties(), now = new Date().getTime(), ads = [];
  Object.keys(all).forEach(function (key) {
    if (key.indexOf(PUBLIC_AD_PREFIX) !== 0) return;
    try {
      var record = JSON.parse(all[key]);
      if (Number(record.expiresAt) > now) ads.push(publicAdSummary(record));
    } catch (err) {}
  });
  ads.sort(function (a, b) { return String(b.createdAt).localeCompare(String(a.createdAt)); });
  return {ok: true, ads: ads};
}

function publicAdGet(id) {
  id = String(id || '');
  if (!/^[a-f0-9]{32}$/.test(id)) return {ok: false, fel: 'ogiltig länk'};
  var raw = props().getProperty(PUBLIC_AD_PREFIX + id);
  if (!raw) return {ok: false, fel: 'annonsen finns inte'};
  var record;
  try { record = JSON.parse(raw); } catch (err) { return {ok: false, fel: 'annonsen finns inte'}; }
  if (Number(record.expiresAt) <= new Date().getTime()) return {ok: false, expired: true};
  return {ok: true, ad: publicAdSummary(record)};
}

function postPublicAd(d) {
  var title = String(d.title || '').trim().slice(0, 120);
  var category = String(d.category || '');
  var intent = String(d.intent || '');
  var name = String(d.name || '').trim().slice(0, 80);
  var email = String(d.email || '').trim().toLowerCase();
  var phone = String(d.phone || '').trim();
  var emailPublic = d.emailPublic === true;
  var place = String(d.place || '').trim().slice(0, 100);
  var price = String(d.price || '').trim().slice(0, 80);
  var description = String(d.description || '').trim();
  var images = d.images || [];
  if (String(d.website || '').trim()) return {ok: false, fel: 'publiceringen kunde inte godkännas'};
  if (!title || !name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) {
    return {ok: false, fel: 'rubrik, namn och giltig e-post krävs'};
  }
  if (!validPublicPhone(phone)) return {ok: false, fel: 'ange ett giltigt telefonnummer som visas offentligt'};
  if (PUBLIC_AD_TYPES.indexOf(category) < 0) return {ok: false, fel: 'ogiltig kategori'};
  if (intent !== 'Säljer' && intent !== 'Söker') return {ok: false, fel: 'välj säljer eller söker'};
  if (description.length > 2000) return {ok: false, fel: 'beskrivningen får vara högst 2 000 tecken'};
  if (Object.prototype.toString.call(images) !== '[object Array]' || images.length > 5) {
    return {ok: false, fel: 'högst fem bilder kan bifogas'};
  }
  if (d.consent !== true) return {ok: false, fel: 'samtycke till publicering krävs'};
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return {ok: false, fel: 'tjänsten är upptagen – försök igen'};
  var createdFiles = [];
  try {
    ensurePublicRequestExpiryTrigger();
    var p = props(), all = p.getProperties(), now = new Date().getTime(), active = 0;
    Object.keys(all).forEach(function (key) {
      if (key.indexOf(PUBLIC_AD_PREFIX) !== 0) return;
      try { if (Number(JSON.parse(all[key]).expiresAt) > now) active++; }
      catch (err) { p.deleteProperty(key); }
    });
    if (active >= PUBLIC_AD_MAX_RECORDS) return {ok: false, fel: 'marknadsplatsen är full just nu'};
    var rateKey = PUBLIC_AD_RATE_PREFIX + Utilities.base64EncodeWebSafe(
      Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, email, Utilities.Charset.UTF_8)).replace(/=+$/, '');
    var lastPost = Number(p.getProperty(rateKey) || 0);
    if (now - lastPost < 24 * 60 * 60 * 1000) return {ok: false, fel: 'en annons per e-postadress kan publiceras per dygn'};
    var id = Utilities.getUuid().replace(/-/g, '').toLowerCase(), storedImages = [], totalImageChars = 0;
    images.forEach(function (data, index) {
      if (typeof data !== 'string' || data.indexOf('data:image/jpeg;base64,') !== 0) throw new Error('Bilder måste vara optimerade JPEG-filer.');
      var encoded = data.slice('data:image/jpeg;base64,'.length);
      totalImageChars += encoded.length;
      if (encoded.length > 250000 || totalImageChars > 800000) throw new Error('Bilderna är för stora. Minska storleken och försök igen.');
      var blob = Utilities.newBlob(Utilities.base64Decode(encoded), 'image/jpeg', 'hampetorp-annons-' + id + '-' + (index + 1) + '.jpg');
      var file = DriveApp.createFile(blob);
      createdFiles.push(file);
      file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
      storedImages.push({id: file.getId(), url: 'https://drive.google.com/uc?export=view&id=' + encodeURIComponent(file.getId())});
    });
    var record = {id: id, title: title, category: category, intent: intent, name: name,
      email: email, emailPublic: emailPublic, phone: phone, place: place, price: price, description: description, images: storedImages,
      createdAt: new Date(now).toISOString(), expiresAt: now + PUBLIC_REQUEST_TTL_MS};
    var serialized = JSON.stringify(record);
    if (Utilities.newBlob(serialized, 'application/json').getBytes().length > 8000) throw new Error('annonsen är för lång');
    p.setProperty(PUBLIC_AD_PREFIX + id, serialized);
    p.setProperty(rateKey, String(now));
    return {ok: true, id: id, expiresAt: record.expiresAt};
  } catch (err) {
    createdFiles.forEach(function (file) { try { file.setTrashed(true); } catch (ignored) {} });
    return {ok: false, fel: String(err).slice(0, 240)};
  } finally {
    lock.releaseLock();
  }
}

function publicAdMessage(d) {
  var id = String(d.adId || ''), name = String(d.name || '').trim().slice(0, 80);
  var email = String(d.email || '').trim().toLowerCase(), message = String(d.message || '').trim();
  if (String(d.website || '').trim()) return {ok: false, fel: 'meddelandet kunde inte skickas'};
  if (!/^[a-f0-9]{32}$/.test(id) || !name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return {ok: false, fel: 'ange namn och en giltig e-postadress'};
  }
  if (!message || message.length > 2000) return {ok: false, fel: 'meddelandet måste vara 1–2 000 tecken'};
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return {ok: false, fel: 'tjänsten är upptagen – försök igen'};
  try {
    var p = props(), raw = p.getProperty(PUBLIC_AD_PREFIX + id);
    if (!raw) return {ok: false, fel: 'annonsen finns inte längre'};
    var record = JSON.parse(raw);
    if (Number(record.expiresAt) <= new Date().getTime()) return {ok: false, fel: 'annonsen har löpt ut'};
    var rateHash = Utilities.base64EncodeWebSafe(Utilities.computeDigest(
      Utilities.DigestAlgorithm.SHA_256, email + '|' + id, Utilities.Charset.UTF_8)).replace(/=+$/, '');
    var rateKey = PUBLIC_AD_MESSAGE_RATE_PREFIX + rateHash;
    if (new Date().getTime() - Number(p.getProperty(rateKey) || 0) < 24 * 60 * 60 * 1000) {
      return {ok: false, fel: 'du har redan skickat en fråga om annonsen idag'};
    }
    MailApp.sendEmail({to: record.email,
      subject: 'Fråga om annonsen: ' + String(record.title || '').replace(/[\r\n]/g, ' ').slice(0, 100),
      body: 'Meddelande om annonsen "' + String(record.title || '') + '" på Hampetorp:\n\n' + message +
        '\n\nFrån: ' + name + '\nE-post för svar: ' + email});
    p.setProperty(rateKey, String(new Date().getTime()));
    return {ok: true};
  } finally {
    lock.releaseLock();
  }
}

function expirePublicRequests() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return 'förfrågningsstädningen kör redan';
  try {
    var p = props(), all = p.getProperties(), now = new Date().getTime(), removed = 0;
    Object.keys(all).forEach(function (key) {
      var isRequest = key.indexOf(PUBLIC_REQUEST_PREFIX) === 0;
      var isAd = key.indexOf(PUBLIC_AD_PREFIX) === 0;
      if (!isRequest && !isAd) return;
      var record;
      try { record = JSON.parse(all[key]); } catch (err) { p.deleteProperty(key); return; }
      if (Number(record.expiresAt) > now) return;
      if (isAd && record.images && record.images.length) {
        var imageFailure = false;
        record.images.forEach(function (image) {
          if (image.deleted || !image.id) return;
          try {
            DriveApp.getFileById(image.id).setTrashed(true);
            image.deleted = true;
            p.setProperty(key, JSON.stringify(record));
          } catch (err) {
            imageFailure = true;
            console.error('Annonsbild kunde inte tas bort: ' + image.id + ' ' + String(err));
          }
        });
        if (imageFailure) return;
      }
      try {
        if (!record.expiryEmailSent) {
          var isMarketAd = isAd;
          var relistUrl = isMarketAd ?
            'https://tokke2.github.io/Hampetorp/kopsalj.html#lagg-in' :
            'https://tokke2.github.io/Hampetorp/forfragan.html#formular';
          MailApp.sendEmail({
            to: String(record.email || ''),
            subject: isMarketAd ? 'Din köp- och säljannons på Hampetorp har löpt ut' : 'Din förfrågan på Hampetorp har löpt ut',
            body: 'Hej!\n\nDin ' + (isMarketAd ? 'annons' : 'förfrågan') +
              ' på Hampetorps webbplats har legat ute i sju dagar och har tagits bort. Vill du fortfarande få kontakt kan du lägga upp den på nytt här: ' +
              relistUrl + '\n\nDet här är ett automatiskt utgångsmeddelande.'
          });
          record.expiryEmailSent = true;
          p.setProperty(key, JSON.stringify(record));
        }
        p.deleteProperty(key);
        removed++;
      } catch (err) {
        // Keep expired content private/unavailable and retry delivery at the next hourly run.
        console.error('Utgångsmejl för publicerat innehåll misslyckades: ' + key + ' ' + String(err));
      }
    });
    Object.keys(all).forEach(function (key) {
      if ((key.indexOf(PUBLIC_REQUEST_RATE_PREFIX) === 0 ||
          key.indexOf(PUBLIC_AD_RATE_PREFIX) === 0 ||
          key.indexOf(PUBLIC_AD_MESSAGE_RATE_PREFIX) === 0) &&
          now - Number(all[key] || 0) > 8 * 24 * 60 * 60 * 1000) p.deleteProperty(key);
    });
    return 'tog bort ' + removed + ' utgångna förfrågningar och annonser';
  } finally {
    lock.releaseLock();
  }
}

/* ------------------------------------------------------------- in/ut */
function doGet(e) {
  var d = (e && e.parameter) || {};
  if (d.action === 'antal') return svar(antal());
  if (d.action === 'public-request') return svar(publicRequestGet(d.id));
  if (d.action === 'public-ads') return svar(publicAdsList());
  if (d.action === 'public-ad') return svar(publicAdGet(d.id));
  return svar({ok: false, fel: 'okänd åtgärd'});
}

function doPost(e) {
  var d = lasData(e);
  try {
    var action = d.action || '';
    if (action === 'robot-logs-ingest') return svar(ingestRobotLogs(d));
    if (action === 'public-request') return svar(postPublicRequest(d));
    if (action === 'public-ad') return svar(postPublicAd(d));
    if (action === 'public-ad-message') return svar(publicAdMessage(d));
    if (action === 'admin-setup') return svar(adminSetup(d));
    if (action === 'admin-login') return svar(adminLogin(d));
    if (action === 'admin-mail-mode') return svar(adminMailMode(d));
    if (action === 'admin-robot-logs') return svar(adminRobotLogs(d));
    if (action === 'admin-set-mail-mode') return svar(adminSetMailMode(d));
    if (action === 'admin-change-password') return svar(adminChangePassword(d));
    if (action === 'admin-logout') return svar(adminLogout(d));
    if (action === 'admin-reset-request') return svar(adminResetRequest());
    if (action === 'admin-reset-confirm') return svar(adminResetConfirm(d));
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
      if (!sessionValid(d, false)) return svar({ok: false, fel: 'fel kod'});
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
