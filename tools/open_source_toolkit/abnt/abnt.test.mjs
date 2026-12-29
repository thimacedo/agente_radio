import assert from 'node:assert/strict';
import { addProtectedAcronyms, formatAuthorABNT2023, parseNameToCsl, postProcessABNT2023, formatTitleEntryABNT } from 'abnt-citation';
import { extractFamilyName } from 'abnt-citation/names';
addProtectedAcronyms(['TJRN','MPRN','CNJ']);
const tests=[
 ['sigla TJRN',()=>assert.equal(formatAuthorABNT2023('TJRN'),'TJRN')],
 ['autor pessoa',()=>assert.equal(postProcessABNT2023('(SILVA, 2023)',true),'(Silva, 2023)')],
 ['citação com página',()=>assert.equal(postProcessABNT2023('(SILVA, 2023, p. 45)',true),'(Silva, 2023, p. 45)')],
 ['instituição composta',()=>assert.deepEqual(parseNameToCsl('Brasil, Ministério da Saúde',{type:'institution'}),{family:'Brasil, Ministério da Saúde'})],
 ['agnome',()=>assert.deepEqual(parseNameToCsl('João Silva Filho',{type:'person'}),{family:'Silva Filho',given:'João'})],
 ['sobrenome composto e agnome/título',()=>assert.deepEqual(parseNameToCsl('Prof. Dr. João da Costa e Silva Neto',{type:'person',stripTitles:true}),{family:'da Costa e Silva Neto',given:'João'})],
 ['sobrenome com conector',()=>assert.equal(extractFamilyName('Maria da Costa e Silva'),'da Costa e Silva')],
 ['título sem autoria',()=>assert.equal(formatTitleEntryABNT('Em busca de um sonho'),'EM BUSCA de um sonho')],
 ['et al. (HTML)',()=>assert.equal(postProcessABNT2023('(SILVA et al., 2023)',true),'(Silva <i>et al.</i>, 2023)')]
];
let passed=0;for(const [n,f] of tests){try{f();passed++;console.log('PASS',n);}catch(e){console.log('FAIL',n,e.message);process.exitCode=1;}}
console.log(`${passed}/${tests.length} PASS`);
