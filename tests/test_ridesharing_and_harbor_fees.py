import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RidesharingAndHarborFeeTests(unittest.TestCase):
    def test_ridesharing_and_requests_show_required_public_phone_contact(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn('option value="samakning"', source)
        self.assertIn("<h3>Samåkning</h3>", source)
        self.assertIn("REQUEST_API_ENDPOINT", source)
        self.assertIn("personalRows.forEach(function(row){row.hidden=correction||rideShare;});", source)
        self.assertIn("id=\'+encodeURIComponent(d.id)", source)
        self.assertIn("E-postadress (privat som standard", source)
        self.assertIn("emailPublic:requestEmailPublic.checked", source)
        self.assertIn("if(d.request.email)", source)
        self.assertIn("telefonnumret du anger visas", source)
        self.assertIn("E-postadressen är privat som standard", source)
        self.assertIn("hemadress", source)
        self.assertIn("sju dagar", source)
        self.assertIn('id="request-phone" name="phone" type="tel" required', source)
        self.assertIn("Telefonnummer (visas offentligt)", source)
        self.assertIn("telefonnumret publiceras öppet", source)

    def test_request_form_uses_unique_public_url_and_expiry_mail_backend(self):
        frontend = (ROOT / "build_site.py").read_text(encoding="utf-8")
        backend = (ROOT / "upprop-backend/UPPROP.gs").read_text(encoding="utf-8")
        self.assertIn("action:'public-request'", frontend)
        self.assertIn("public-request&id=", frontend)
        self.assertIn("PUBLIC_REQUEST_TTL_MS = 7 * 24 * 60 * 60 * 1000", backend)
        self.assertIn("ScriptApp.newTrigger('expirePublicRequests').timeBased().everyHours(1).create()", backend)
        self.assertIn("MailApp.sendEmail({", backend)
        self.assertIn("Din förfrågan på Hampetorp har löpt ut", backend)
        self.assertIn("p.deleteProperty(key)", backend)
        self.assertIn("PUBLIC_REQUEST_MAX_RECORDS = 40", backend)
        self.assertIn("UPPROP_ENDPOINT = os.environ.get(\"UPPROP_ENDPOINT\", \"\").strip()", frontend)
        self.assertIn("en förfrågan per e-postadress kan publiceras per dygn", backend)
        workflow = (ROOT / ".github/workflows/daily-robot.yml").read_text(encoding="utf-8")
        docs = (ROOT / "upprop-backend/LÄS-MIG.md").read_text(encoding="utf-8")
        self.assertIn("UPPROP_ENDPOINT: ${{ vars.UPPROP_ENDPOINT }}", workflow)
        self.assertIn("Settings → Secrets and variables → Actions → Variables", docs)

    def test_backend_publication_requires_consent_and_expires_record(self):
        script = r"""
const fs = require('fs');
const vm = require('vm');
const crypto = require('crypto');
const source = fs.readFileSync(process.argv[1], 'utf8');
const store = {};
const triggers = [];
const sent = [];
const properties = {
  getProperty: key => Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null,
  setProperty: (key, value) => { store[key] = String(value); },
  deleteProperty: key => { delete store[key]; },
  getProperties: () => Object.assign({}, store)
};
const context = {
  PropertiesService: {getScriptProperties: () => properties},
  LockService: {getScriptLock: () => ({tryLock: () => true, releaseLock: () => {}})},
  ScriptApp: {
    getProjectTriggers: () => triggers,
    newTrigger: name => ({timeBased: () => ({everyHours: () => ({create: () => triggers.push({getHandlerFunction: () => name})})})})
  },
  MailApp: {sendEmail: message => sent.push(message)},
  Utilities: {
    DigestAlgorithm: {SHA_256: 'sha256'}, Charset: {UTF_8: 'utf8'},
    computeDigest: (algorithm, value) => crypto.createHash(algorithm).update(value).digest(),
    base64EncodeWebSafe: value => Buffer.from(value).toString('base64url'),
    getUuid: () => '12345678-1234-1234-1234-123456789abc',
    newBlob: value => ({getBytes: () => Buffer.from(value)})
  }
};
vm.runInNewContext(source, context);
const rejected = context.postPublicRequest({type:'formedling', email:'person@example.se', phone:'070-123 45 67', text:'Hej', consent:false});
if (rejected.ok) throw new Error('Must require explicit publication consent');
const missingPhone = context.postPublicRequest({type:'formedling', email:'person@example.se', text:'Hej', consent:true});
if (missingPhone.ok) throw new Error('Must require a public phone number');
const posted = context.postPublicRequest({type:'formedling', name:'Alex', place:'Hampetorp', email:'person@example.se', phone:'070-123 45 67', text:'Hej', consent:true});
if (!posted.ok || !/^[a-f0-9]{32}$/.test(posted.id)) throw new Error('Valid request should publish with unique ID');
const publicRequest = context.publicRequestGet(posted.id);
if (!publicRequest.ok || publicRequest.request.phone !== '070-123 45 67') throw new Error('Published phone number should be visible');
if (Object.prototype.hasOwnProperty.call(publicRequest.request, 'email')) throw new Error('Request email must remain private by default');
const optInId = 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb';
store['public_request_' + optInId] = JSON.stringify({email:'show@example.se',emailPublic:true,expiresAt:Date.now()+60000});
const emailOptIn = context.publicRequestGet(optInId);
if (emailOptIn.request.email !== 'show@example.se') throw new Error('Request email should appear only after opt-in');
const duplicate = context.postPublicRequest({type:'formedling', email:'person@example.se', phone:'070-123 45 67', text:'Igen', consent:true});
if (duplicate.ok) throw new Error('Same email must be rate limited');
store['public_request_' + posted.id] = JSON.stringify({email:'person@example.se', expiresAt:0});
if (!context.publicRequestGet(posted.id).expired) throw new Error('Expired request should no longer be public');
context.expirePublicRequests();
if (sent.length !== 1 || store['public_request_' + posted.id]) throw new Error('Expiry should email once and delete request');
"""
        result = subprocess.run(
            ["node", "-e", script, str(ROOT / "upprop-backend/UPPROP.gs")],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_backend_marketplace_ad_expires_and_keeps_seller_email_private(self):
        script = r"""
const fs = require('fs');
const vm = require('vm');
const crypto = require('crypto');
const source = fs.readFileSync(process.argv[1], 'utf8');
const store = {}, triggers = [], sent = [];
const properties = {
  getProperty: key => Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null,
  setProperty: (key, value) => { store[key] = String(value); },
  deleteProperty: key => { delete store[key]; }, getProperties: () => Object.assign({}, store)
};
const context = {
  PropertiesService: {getScriptProperties: () => properties},
  LockService: {getScriptLock: () => ({tryLock: () => true, releaseLock: () => {}})},
  ScriptApp: {getProjectTriggers: () => triggers,
    newTrigger: name => ({timeBased: () => ({everyHours: () => ({create: () => triggers.push({getHandlerFunction: () => name})})})})},
  MailApp: {sendEmail: message => sent.push(message)},
  Utilities: {DigestAlgorithm: {SHA_256:'sha256'}, Charset:{UTF_8:'utf8'},
    computeDigest:(algorithm,value)=>crypto.createHash(algorithm).update(value).digest(),
    base64EncodeWebSafe:value=>Buffer.from(value).toString('base64url'),
    getUuid:()=> 'abcdefab-cdef-abcd-efab-cdefabcdefab',
    newBlob:value=>({getBytes:()=>Buffer.from(value)})}
};
vm.runInNewContext(source, context);
const missingPhone=context.postPublicAd({title:'Säljer roddbåt',category:'Båtar & marin',intent:'Säljer',
  name:'Alex',email:'seller@example.se',place:'Hampetorp',price:'1 000 kr',description:'Fin båt',images:[],consent:true});
if(missingPhone.ok)throw new Error('Marketplace publishing must require a public phone number');
const ad=context.postPublicAd({title:'Säljer roddbåt',category:'Båtar & marin',intent:'Säljer',
  name:'Alex',email:'seller@example.se',phone:'070-123 45 67',place:'Hampetorp',price:'1 000 kr',description:'Fin båt',images:[],consent:true});
if(!ad.ok)throw new Error(ad.fel||'Ad should publish');
const publicAd=context.publicAdGet(ad.id);
if(!publicAd.ok||publicAd.ad.title!=='Säljer roddbåt')throw new Error('Public ad page should resolve');
if(publicAd.ad.phone!=='070-123 45 67')throw new Error('Public ad phone number should be visible');
if(Object.prototype.hasOwnProperty.call(publicAd.ad,'email'))throw new Error('Seller email must be private by default');
const adEmailOptIn=context.publicAdSummary({id:'other',email:'show@example.se',emailPublic:true});
if(adEmailOptIn.email!=='show@example.se')throw new Error('Seller email should be public only after opt-in');
if(context.publicAdsList().ads.length!==1)throw new Error('Public listing should include active ad');
const msg=context.publicAdMessage({adId:ad.id,name:'Buyer',email:'buyer@example.se',message:'Finns båten kvar?'});
if(!msg.ok||sent[0].to!=='seller@example.se')throw new Error('Buyer message should route privately to seller');
store['public_ad_'+ad.id]=JSON.stringify({id:ad.id,title:'Säljer roddbåt',email:'seller@example.se',expiresAt:0,images:[]});
if(!context.publicAdGet(ad.id).expired)throw new Error('Expired ad must become unavailable');
context.expirePublicRequests();
if(store['public_ad_'+ad.id]||sent.length!==2||sent[1].to!=='seller@example.se')throw new Error('Expiry should email the seller and delete the ad');
"""
        result = subprocess.run(
            ["node", "-e", script, str(ROOT / "upprop-backend/UPPROP.gs")],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_private_fact_corrections_remain_drafts(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("if(correction){\n        var draft=", source)
        self.assertIn("Rättelseförslag granskas manuellt", source)

    def test_person_to_person_wording_uses_formedling(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("Förmedling – privatpersoner emellan", source)
        self.assertIn("Vad menas med förmedling mellan privatpersoner?", source)
        self.assertNotIn("medhandling", source.lower())

    def test_harbor_prices_are_attributed_and_warned_as_unverified(self):
        source = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("Maringuiden listar 35 kr/dygn", source)
        self.assertIn("har inte kunnat bekräftas som aktuella av hamnägaren", source)
        self.assertIn("https://www.shb-klubb.com/kontakt/", source)
        self.assertNotIn("Hamnavgift cirka 35 kr/dygn", source)
        self.assertNotIn("Hamnavgift:</strong> ca 35 kr/dygn", source)


if __name__ == "__main__":
    unittest.main()
