const fs=require('fs');const O=require('/tmp/obf/node_modules/javascript-obfuscator');
const {minify}=require('/tmp/obf/node_modules/html-minifier-terser');
(async()=>{
 let html=fs.readFileSync(process.argv[2],'utf8');
 const m=html.match(/<script>([\s\S]*?)<\/script>/); 
 const js=O.obfuscate(m[1],{compact:true,controlFlowFlattening:true,controlFlowFlatteningThreshold:0.5,
   stringArray:true,stringArrayEncoding:['base64'],stringArrayThreshold:0.8,identifierNamesGenerator:'hexadecimal',
   renameGlobals:false,reservedNames:['^onDropped$','^onImageDropped$','^onYtProgress$'],selfDefending:false,numbersToExpressions:true,splitStrings:true,splitStringsChunkLength:8}).getObfuscatedCode();
 html=html.replace(m[0],()=>'<script>'+js+'</script>');
 html=await minify(html,{collapseWhitespace:true,removeComments:true,minifyCSS:true});
 html=html.replace('<head>','<head><!-- Prizma © 2026 kultHERE. All rights reserved. Copying, modification and redistribution are prohibited. -->');
 fs.writeFileSync(process.argv[3],html);
})();
