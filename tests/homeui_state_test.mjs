import {readFile} from "node:fs/promises";

const source = await readFile("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/ui-state.js","utf8");
const moduleUrl = `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const {
  canonicalAssetUrl,
  deriveUiState,
  progressState
} = await import(moduleUrl);

const cases = [
  [{provisioning:{state:"unconfigured"},status:{platformMqttConnected:false},config:{platform:{provisioned:false}}},"unconfigured","unconfigured",false],
  [{provisioning:{state:"discovering"},status:{platformMqttConnected:false},config:{platform:{provisioned:false}}},"requesting_code","connecting",false],
  [{provisioning:{state:"awaiting_user"},status:{platformMqttConnected:false},config:{platform:{provisioned:false}}},"awaiting_approval","connecting",false],
  [{provisioning:{state:"exchanging"},status:{platformMqttConnected:false},config:{platform:{provisioned:false}}},"profile","connecting",false],
  [{provisioning:{state:"mqtt_connecting"},status:{platformMqttConnected:false},config:{platform:{provisioned:true}}},"mqtt","connecting",true],
  [{provisioning:{state:"mqtt_connecting"},status:{platformMqttConnected:true},config:{platform:{provisioned:true}}},"inventory","connecting",true],
  [{provisioning:{state:"connected"},status:{platformMqttConnected:true},config:{platform:{provisioned:true}}},"connected","connected",true],
  [{provisioning:{state:"connected"},status:{platformMqttConnected:false},config:{platform:{provisioned:true}}},"offline","offline",true],
  [{provisioning:{state:"failed",errorCode:"failed"},status:{platformMqttConnected:false},config:{platform:{provisioned:false}}},"error","error",false]
];

for (const [input,phase,connection,identityInstalled] of cases) {
  const result = deriveUiState(input);
  if (result.phase !== phase || result.connection !== connection || result.identityInstalled !== identityInstalled) {
    throw Error(`unexpected flow: ${JSON.stringify({input,result,phase,connection,identityInstalled})}`);
  }
}

const inventory = deriveUiState(cases[5][0]);
if (progressState(inventory,2) !== "complete" || progressState(inventory,3) !== "current") {
  throw Error("inventory progress is not deterministic");
}

const config = {platform:{host:"iot.umec.space"}};
if (canonicalAssetUrl({assetUrl:"https://iot.umec.space/manager/master/assets/abc"},config) !== "https://iot.umec.space/manager/master/assets/abc") {
  throw Error("canonical asset URL was rejected");
}
for (const candidate of ["http://iot.umec.space/asset","https://evil.example/asset","javascript:alert(1)","not-a-url"]) {
  if (canonicalAssetUrl({assetUrl:candidate},config) !== null) throw Error(`unsafe asset URL accepted: ${candidate}`);
}

console.log(`homeui state tests: ${cases.length} states passed`);
