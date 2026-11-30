import io, json, hashlib, sys, tarfile, tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import normalized_config, public_url, config_values
from prepare import validate_lock, original_config_input, validate_patch_scope
from verify_ipk import ar_members,tar_members,parse_control,read_ipk,dependencies,module_info
import check_kernel
import finalize

def archive(files):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w:gz') as tf:
        for name,data in files.items():
            entry=tarfile.TarInfo(name);entry.size=len(data);tf.addfile(entry,io.BytesIO(data))
    return out.getvalue()

def elf_module(machine=183):
    names=b'\0.shstrtab\0.modinfo\0.strtab\0.symtab\0'
    strings=b'\0nf_conntrack_find_get\0'
    metadata=b'vermagic=6.6.158 SMP mod_unload aarch64\0license=GPL\0'
    symbols=bytes(24)+struct.pack('<IBBHQQ',1,0x10,0,0,0,0)
    chunks=[names,metadata,strings,symbols]
    offsets=[];body=b''
    for chunk in chunks:offsets.append(64+len(body));body+=chunk
    section_offset=64+len(body)
    ident=b'\x7fELF'+bytes([2,1,1,0])+bytes(8)
    header=struct.pack('<16sHHIQQQIHHHHHH',ident,1,machine,1,0,0,section_offset,0,64,0,0,64,5,1)
    sections=bytes(64)
    for i,(name,kind) in enumerate([(b'.shstrtab',3),(b'.modinfo',1),(b'.strtab',3),(b'.symtab',2)]):
        sections+=struct.pack('<IIQQQQIIQQ',names.index(name),kind,0,0,offsets[i],len(chunks[i]),3 if kind==2 else 0,1 if kind==2 else 0,8 if kind==2 else 1,24 if kind==2 else 0)
    return header+body+sections

class Guards(unittest.TestCase):
    def test_cloud_pipelines_propagate_failures(self):
        import yaml
        workflow=Path(__file__).resolve().parents[1]/'.github/workflows/build-oaf.yml'
        config=yaml.load(workflow.read_text(encoding='utf-8'),Loader=yaml.BaseLoader)
        self.assertEqual(config['defaults']['run']['shell'],'bash')
    def test_openwrt_hyphenated_package_options(self):
        self.assertEqual(config_values('CONFIG_PACKAGE_kmod-oaf=m\nCONFIG_TARGET_mediatek=y\n'),
                         {'CONFIG_PACKAGE_kmod-oaf':'m','CONFIG_TARGET_mediatek':'y'})
    def test_config_is_order_independent(self):
        self.assertEqual(normalized_config('# note\nCONFIG_B=m\nCONFIG_A=y\n'),b'CONFIG_A=y\nCONFIG_B=m\n')
    def test_config_changes_are_detected(self):
        self.assertNotEqual(normalized_config('CONFIG_A=y'),normalized_config('CONFIG_A=m'))
    def test_private_url_credentials_rejected(self):
        for url in ['http://example.org/x','https://token@example.org/x','https://example.org/x?token=secret']:
            with self.assertRaises(RuntimeError):public_url(url)
    def test_missing_original_source_fails(self):
        with patch('prepare.LOCK',{'source':{'feeds':[],'patches':[]}}):
            with self.assertRaisesRegex(RuntimeError,'original build'):validate_lock('source')
    def test_original_config_escape_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'escapes'):
            original_config_input({'path':'private/reference/kernel-config.gz','sha256':'0'*64,'provenance':'test'})
    def test_original_config_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'config/historical';folder.mkdir(parents=True)
            (folder/'config.buildinfo').write_bytes(b'CONFIG_TARGET=y\n')
            with patch('prepare.ROOT',root):
                with self.assertRaisesRegex(RuntimeError,'hash mismatch'):
                    original_config_input({'path':'config/historical/config.buildinfo','sha256':'0'*64,'provenance':'test'})
    def test_reconstruct_requires_config_and_feeds(self):
        with patch('prepare.LOCK',{'source':{'feeds':[],'patches':[]}}):
            with self.assertRaisesRegex(RuntimeError,'original build'):validate_lock('reconstruct')
    def test_reconstruct_cannot_pass_delivery_gate(self):
        with patch.dict('os.environ',{'MODE':'reconstruct'}),patch.object(finalize,'init'),patch.object(sys,'argv',['finalize.py','gate']):
            with self.assertRaisesRegex(RuntimeError,'cannot publish'):finalize.main()
    def test_locked_patch_scope_evidence_hashes_match(self):
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/'config/build-lock.json').read_text(encoding='utf-8'))
        validate_patch_scope(lock['source'])
        original_config_input(lock['source']['original_config'])

    def test_patch_scope_cannot_use_unproven_coverage(self):
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/'config/build-lock.json').read_text(encoding='utf-8'))['source']
        fake=dict(lock);fake['commit']='0'*40
        with self.assertRaisesRegex(RuntimeError,'source differs'):validate_patch_scope(fake)
        fake=dict(lock);fake['kernel_patch_audit']={'path':'config/kernel-patch-audit.json','sha256':'0'*64}
        with self.assertRaisesRegex(RuntimeError,'hash mismatch'):validate_patch_scope(fake)
    def test_missing_sdk_fails(self):
        with patch('prepare.LOCK',{'sdk':None}):
            with self.assertRaisesRegex(RuntimeError,'historical SDK'):validate_lock('sdk')
    def test_truncated_ar_fails(self):
        with self.assertRaises(RuntimeError):ar_members(b'!<arch>\ntruncated')
    def test_path_traversal_fails(self):
        for name in ['../../etc/passwd','/etc/passwd']:
            with self.assertRaises(RuntimeError):tar_members(archive({name:b'x'}))
    def test_router_relative_symlink_is_confined(self):
        for path,target,allowed in [('etc/modules-boot.d/10-test','../modules.d/10-test',True),('link','../../outside',False)]:
            output=io.BytesIO()
            with tarfile.open(fileobj=output,mode='w:gz') as archive_file:
                entry=tarfile.TarInfo(path);entry.type=tarfile.SYMTYPE;entry.linkname=target;archive_file.addfile(entry)
            if allowed:self.assertEqual(tar_members(output.getvalue())[path]['link'],target)
            else:
                with self.assertRaisesRegex(RuntimeError,'Unsafe archive link'):tar_members(output.getvalue())
    def test_duplicate_metadata_fails(self):
        with self.assertRaises(RuntimeError):parse_control('Package: x\nPackage: y\nVersion: 1\nArchitecture: all')
    def test_dependency_full_abi_preserved(self):
        version='6.6.158~06f02ebb77fcf1359d7fbdd53f80e5d3-r1'
        dep=dependencies({'Depends':f'kernel (= {version}), libc, x (>= 2) | y'})
        self.assertEqual(dep[0],[('kernel','=',version)])
        self.assertEqual(dep[2],[('x','>=','2'),('y',None,None)])
    def test_invalid_dependency_rejected(self):
        with self.assertRaises(RuntimeError):dependencies({'Depends':'kernel (= a) trailing'})
    def test_non_elf_module_rejected(self):
        with self.assertRaises(Exception):module_info(b'not an ELF module')
    def test_real_elf_module_metadata_and_undefined_symbols(self):
        info,undefined=module_info(elf_module())
        self.assertEqual(info['vermagic'],'6.6.158 SMP mod_unload aarch64')
        self.assertEqual(undefined,{'nf_conntrack_find_get'})
    def test_foreign_elf_module_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'AArch64'):module_info(elf_module(machine=62))
    def test_ipk_container_read(self):
        control=b'Package: test-fixture\nVersion: 1\nArchitecture: all\n'
        payload=archive({'debian-binary':b'2.0\n','control.tar.gz':archive({'./control':control}),'data.tar.gz':archive({'./usr/share/test':b'fixture'})})
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'fixture.ipk';f.write_bytes(payload)
            result=read_ipk(f);self.assertEqual(result['metadata']['Package'],'test-fixture')
            self.assertEqual(result['files']['usr/share/test']['data'],b'fixture')
    def test_non_ipk_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'bad.ipk';f.write_bytes(archive({'data.tar.gz':b'bad'}))
            with self.assertRaises(RuntimeError):read_ipk(f)
    def test_no_artifacts_no_delivery(self):
        with tempfile.TemporaryDirectory() as d,patch.object(finalize,'ROOT',Path(d)),patch.object(finalize,'init'),patch.object(sys,'argv',['finalize.py','gate']):
            with self.assertRaises(RuntimeError):finalize.main()
    def kernel_case(self,declared_hash,expected_hash):
        with tempfile.TemporaryDirectory() as d:
            k=Path(d)/'linux';k.mkdir();diag=Path(d)/'diagnostics';diag.mkdir()
            (k/'include/config').mkdir(parents=True)
            cfg='CONFIG_MODULES=y\nCONFIG_ARM64=y\n'
            digest=hashlib.sha256(normalized_config(cfg)).hexdigest()
            (k/'.config').write_text(cfg);(k/'.config.set').write_text(cfg)
            (k/'.vermagic').write_text(declared_hash)
            (k/'include/config/kernel.release').write_text('6.6.158\n')
            target={'abi':expected_hash,'kernel_release':'6.6.158','runtime_config_normalized_sha256':digest,'required_config':{'CONFIG_ARM64':'y'}}
            with patch.object(check_kernel,'find_kernel',return_value=k),patch.object(check_kernel,'init'),patch.object(check_kernel,'DIAG',diag),patch.object(check_kernel,'TARGET',target):
                return check_kernel.main()
    def test_natural_abi_calculation(self):
        natural=hashlib.md5(b'CONFIG_ARM64=y\nCONFIG_MODULES=y\n').hexdigest()
        self.kernel_case(natural,natural)
    def test_forged_vermagic_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'Natural ABI mismatch'):self.kernel_case('0'*32,'0'*32)
    def test_mismatched_target_abi_rejected(self):
        natural=hashlib.md5(b'CONFIG_ARM64=y\nCONFIG_MODULES=y\n').hexdigest()
        with self.assertRaisesRegex(RuntimeError,'Natural ABI mismatch'):self.kernel_case(natural,'0'*32)

if __name__=='__main__':unittest.main()
