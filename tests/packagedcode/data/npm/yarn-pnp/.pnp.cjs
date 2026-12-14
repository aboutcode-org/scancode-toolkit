// Test fixture in the real Yarn Berry shape.
// packageRegistryData is a LIST of [ident, [[reference, data], ...]] pairs.
// References are locators ("npm:7.0.0"), not plain versions. The first
// entry, with null ident and null reference, is the top-level workspace
// root itself. Expected packages: @babel/core 7.0.0 and lodash 4.17.21.
const RAW_RUNTIME_STATE = {"packageRegistryData": [[null, [[null, {"packageLocation": "./", "packageDependencies": [["@babel/core", "npm:7.0.0"], ["lodash", "npm:4.17.21"]], "linkType": "SOFT"}]]], ["@babel/core", [["npm:7.0.0", {"packageLocation": "./.yarn/cache/@babel-core-npm-7.0.0-abc.zip/node_modules/@babel/core/", "packageDependencies": [], "linkType": "HARD"}]]], ["lodash", [["npm:4.17.21", {"packageLocation": "./.yarn/cache/lodash-npm-4.17.21-def.zip/node_modules/lodash/", "packageDependencies": [], "linkType": "HARD"}]]]]};
