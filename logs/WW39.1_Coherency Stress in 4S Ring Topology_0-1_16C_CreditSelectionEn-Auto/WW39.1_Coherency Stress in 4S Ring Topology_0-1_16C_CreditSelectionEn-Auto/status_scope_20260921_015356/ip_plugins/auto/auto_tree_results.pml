@startuml auto_tree-Results-Results D-Tree
hide empty description
legend right
	| Color | edge |
	|<#ff0000>| false |
	|<#00ff00>| true |
	|<#0000ff>| requirement |
	|<#add8e6>| input |
	|<#D3D3D3>| not run or skipped |
endlegend
state "check_ipc_power_status" as 0ad162cb_63af_36cb_9b79_fde2b82f1a35: Result: PASS
state "check_ipc_connection" as 0494b327_08d0_3680_985b_83bebef7b8dd: Result: PASS
state "check_ipc_hooks" as 0a31474f_6caf_35ef_9658_a838afd4cf12: Result: None
state "check_host" as 4e55254a_2818_3a53_882f_ac4ce4ba0994: Result: SPOOFPASS
state "vr_peak_power" as b08af120_77c3_3c7b_88dd_37fea9b3dd78: Result: 20
state "check_ipc_taps" as 117e2e74_e968_3c14_a19a_0ab614941237: Result: PASS
state "stg1_done" as 950df83a_e0d0_3b44_a228_04b1e08b39da: Result: PASS
state " ==SPOOFPASS" as a6637f6e_3728_386e_a071_6c2a8a1e3dfb
state " >0" as 87cc533c_a773_3ada_b9a7_2a51e42fc0e9
state " ==PASS" as 94d7b99b_1c2f_311d_b1aa_d45ddc2168f5
state "stg1_did_not_complete" as a83f4f4b_39fe_3426_ab03_bcadda18cd7a: Result: SkippedRun
state " ==SkippedRun" as a5f762c2_afd0_3031_bc45_c8665a1b7645
state "stg2_cpu_reset_ph1_check_straps" as 6ef6d139_815e_3941_91e0_2c89530f21ea: Result: SPOOFPASS
state " ==PASS" as 5fd4f9d4_16ee_345a_82a4_103a41b9e9e8
state "stg2_cpu_reset_ph1_check_xxAUXPOWERGOOD" as fa092947_d007_3773_8294_181bd045921d: Result: PASS
state "stg2_cpu_reset_ph1_check_rst_fsm" as 842350df_8284_39b3_bfb2_853e3682be72: Result: SkippedRun
state " ==FAIL" as c526992e_b464_3fb0_b0f8_336768c9b51a
state "stg2_cpu_reset_ph1_check_resume0_and_1" as 5500e326_5b48_3950_bf3c_250c19a4840a: Result: SkippedRun
state "stg2_cpu_reset_ph1_check_fuse_pull_and_noerror" as d70a156d_2250_36c2_9254_e8de6ffd0588: Result: SkippedRun
state "stg2_cpu_reset_ph1_check_s3m_fuse_pull_and_nohalt" as eb4ea38a_50bc_3506_b8c9_d65038b7dc7c: Result: SkippedRun
state "stg2_cpu_reset_ph2_check_wake_logic" as eb1fac95_3114_3e53_a810_51e8c18778fc: Result: PASS
state " ==SPOOFPASS" as 83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5
state "stg2_cpu_reset_ph3_check_S3M" as 17dcb036_268b_3444_8a5d_47ef61310604: Result: PASS
state "stg2_cpu_reset_ph3_check_fuse_sense" as 93419e90_6364_39fa_92c6_7bc7e45998b3: Result: SPOOFPASS
state "stg2_cpu_reset_ph3_check_isclk" as 2a6da7a3_6e0b_39f9_bf7d_98951132dbf5: Result: SPOOFPASS
state "stg2_cpu_reset_check_hwrs_status" as 5ceb7c5b_7217_31b7_a9ef_b950b49e3825: Result: {'socket0.io0': 0x3f, 'socket0.io1': 0x3f, 'socket1.io0': 0x3f, 'socket1.io1': 0x3f, 'socket2.io0': 0x3f, 'socket2.io1': 0x3f, 'socket3.io0': 0x3f, 'socket3.io1': 0x3f, 'socket0.compute0': 0x3f, 'socket1.compute0': 0x3f, 'socket2.compute0': 0x3f, 'socket3.compute0': 0x3f}
state "stg2_cpu_reset_hwrs_ph3_done" as 9ef9c674_5db9_353c_a86b_4964c674d93e: Result: PASS
state "stg2_cpu_reset_check_primecode_reset_sequence" as ba010890_f489_3b9d_849d_b5ed8613f322: Result: {'socket0.io0': 0x4e004e, 'socket0.io1': 0x4e004e, 'socket1.io0': 0x4e004e, 'socket1.io1': 0x4e004e, 'socket2.io0': 0x4e004e, 'socket2.io1': 0x4e004e, 'socket3.io0': 0x4e004e, 'socket3.io1': 0x4e004e, 'socket0.compute0': 0x510051, 'socket1.compute0': 0x510051, 'socket2.compute0': 0x510051, 'socket3.compute0': 0x510051}
state " ==PASS" as ff0b7c6b_f8f1_39d2_9f4b_06a63590be2e
state "stg2_cpu_reset_hwrs_ph4_done" as 85be0a2f_1c4c_3406_9509_29cab81da58d: Result: PASS
state "stg2_cpu_reset_primecode_ph4_done" as ffcc46d6_bfee_3887_9c22_0ffeb24a4da4: Result: PASS
state "stg2_cpu_reset_ph4_done" as 3b382f0e_fb23_3d1c_b2b0_270e0c663a34: Result: PASS
state " ==PASS" as f3b37ff7_5b20_3fee_8919_ab54d3ec16d6
state " ==PASS" as c3c041ce_4092_3d2d_a1b1_81aea8494a13
state "stg2_cpu_reset_primecode_ph5_done" as 92652010_5e3e_3c9b_af7e_7f0729f6e59c: Result: PASS
state " ==PASS" as 6f41f7ea_2d29_3c63_83ac_e1f0b6973755
state "stg2_cpu_reset_ph5_done" as 47dcd61e_50b6_3385_9876_8299f8832dd5: Result: PASS
state " ==PASS" as 015e833e_1e00_348d_a022_63208ca5e5ab
state "stg2_cpu_reset_ph6_done" as 5d8e9ede_1dfd_3607_955f_0bd30a89641d: Result: PASS
state " ==PASS" as 3a9cbd11_e8c3_3a61_a0e0_3f21ed74f87f
state "check_cha" as 8bc4c627_efa9_3919_99a9_8bf6ddefc21a: Result: FAIL
state " ==PASS" as b1e31925_64fe_3ac5_8eb8_e732a3f2768b
state "check_hiop" as f076ad35_a888_32cf_9a3c_b535059a8d3a: Result: FAIL
state "check_core" as 2d272822_bf7e_334e_a4c6_456d313f8384: Result: PASS
state "check_core_pma" as abd7f91f_d0d9_348d_9f1a_52f8e291d8f3: Result: FAIL
state "check_s3m" as 5e3f204b_0757_36dc_ac56_5b76ac8e195b #Orange: Result: Exception
state "check_ubox" as 6e036d75_905b_362d_a06f_628ea611c2d8: Result: PASS
state "check_pm" as 0278c0c6_b50a_37f1_8eea_a5a3011a5726: Result: PASS
state "check_mem" as 51257919_e33b_3ff2_bdcb_b85d3130c087: Result: FAIL
state "check_mdf" as af1a8a50_a5e5_3006_beeb_9b955b66b2cf #Orange: Result: Exception
state "check_oobmsm" as b1f1c8c1_501f_3404_93f4_2bef98f5748f: Result: FAIL
state "check_upi" as 6b7e7f7f_99ac_3912_bec7_e1dee2542622: Result: FAIL
state "check_pcie" as dbaa6297_724c_3ea7_85b0_525438c9383f: Result: FAIL
state "check_cxl" as 5f411b12_98e1_34a4_879c_a4089c094e48: Result: PASS
state "check_ieh" as ad80e0c6_6221_38e7_8b2f_a101aed24e2b: Result: FAIL
state "add_mca" as bdaadb93_ca24_326c_b1ef_1a9557bb6363: Result: SkippedRun
state "force_add_mca" as 1d08522e_14ab_3f7d_a8ab_34d9232d09b7: Result: PASS
state " ==SkippedRun" as 957eac3b_a7ea_361c_a99f_b7e373c47fa3
state "stg3_read_bios_postcode" as e7cfcf29_56fa_3348_99e4_ac9e7dac172c: Result: {'major': 88, 'minor': 0, 'error_major': 0, 'error_minor': 0, 'error_post_major': 0, 'error_post_minor': 0}
state "stg3_bios_checks" as d9922ad2_efda_395a_9dd3_c7c99f224691: Result: TODO
state "stg3_bios_done" as a8213450_042d_3078_87ed_5b874a0c6d7d: Result: PASS
state "stg3_bios_did_not_complete" as afb47f0c_2ba4_3631_b2db_2a10228588e8: Result: SkippedRun
state " ==SkippedRun" as 9d03f7c6_7cde_3a86_b9dc_01734cec64bc
state "stg4_os_checks" as 6f15db92_c27c_35a5_93e2_135cd2c1ba2d: Result: PASS
state " ==PASS" as edca5590_08f4_3e30_bf54_ac14ee69b6b1
state "stg4_os_done" as e41a5529_e4b9_3c8e_87fd_efdad3f0cbe9: Result: PASS
state " ==PASS" as e904599d_fe90_3144_804d_29fa8627712d
state "stg5_post_os_workload_checks" as a49dd29e_b1dd_371a_9e5f_8402170be837: Result: PASS
state " ==PASS" as d0130f1c_e637_375d_a6ad_dbf0fe9268e3
state "last_resort" as 61035216_96c8_3684_af70_c74e922cfb7f: Result: PASS
state " ==PASS" as 28f6da27_de28_3a53_a2ff_e3765fddce30
0ad162cb_63af_36cb_9b79_fde2b82f1a35 -[#red,dashed]-> c526992e_b464_3fb0_b0f8_336768c9b51a: """"
4e55254a_2818_3a53_882f_ac4ce4ba0994 -[#green,bold]-> a6637f6e_3728_386e_a071_6c2a8a1e3dfb: """"
b08af120_77c3_3c7b_88dd_37fea9b3dd78 -[#green,bold]-> 87cc533c_a773_3ada_b9a7_2a51e42fc0e9: """"
117e2e74_e968_3c14_a19a_0ab614941237 -[#green,bold]-> 94d7b99b_1c2f_311d_b1aa_d45ddc2168f5: """"
950df83a_e0d0_3b44_a228_04b1e08b39da -[#red,dashed]-> a5f762c2_afd0_3031_bc45_c8665a1b7645: """"
950df83a_e0d0_3b44_a228_04b1e08b39da -[#grey,bold]-> 5fd4f9d4_16ee_345a_82a4_103a41b9e9e8: """"
a6637f6e_3728_386e_a071_6c2a8a1e3dfb -[#green,bold]-> 950df83a_e0d0_3b44_a228_04b1e08b39da: """"
87cc533c_a773_3ada_b9a7_2a51e42fc0e9 -[#green,bold]-> 950df83a_e0d0_3b44_a228_04b1e08b39da: """"
94d7b99b_1c2f_311d_b1aa_d45ddc2168f5 -[#green,bold]-> 950df83a_e0d0_3b44_a228_04b1e08b39da: """"
a5f762c2_afd0_3031_bc45_c8665a1b7645 -[#red,dashed]-> a83f4f4b_39fe_3426_ab03_bcadda18cd7a: """"
6ef6d139_815e_3941_91e0_2c89530f21ea -[#green,bold]-> 83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> 6ef6d139_815e_3941_91e0_2c89530f21ea: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> fa092947_d007_3773_8294_181bd045921d: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> 842350df_8284_39b3_bfb2_853e3682be72: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> 5500e326_5b48_3950_bf3c_250c19a4840a: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> d70a156d_2250_36c2_9254_e8de6ffd0588: """"
5fd4f9d4_16ee_345a_82a4_103a41b9e9e8 -[#grey,bold]-> eb4ea38a_50bc_3506_b8c9_d65038b7dc7c: """"
c526992e_b464_3fb0_b0f8_336768c9b51a -[#red,dashed]-> 842350df_8284_39b3_bfb2_853e3682be72: """"
c526992e_b464_3fb0_b0f8_336768c9b51a -[#red,dashed]-> 5500e326_5b48_3950_bf3c_250c19a4840a: """"
c526992e_b464_3fb0_b0f8_336768c9b51a -[#red,dashed]-> d70a156d_2250_36c2_9254_e8de6ffd0588: """"
c526992e_b464_3fb0_b0f8_336768c9b51a -[#red,dashed]-> eb4ea38a_50bc_3506_b8c9_d65038b7dc7c: """"
83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5 -[#green,bold]-> eb1fac95_3114_3e53_a810_51e8c18778fc: """"
83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5 -[#green,bold]-> 17dcb036_268b_3444_8a5d_47ef61310604: """"
83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5 -[#green,bold]-> 93419e90_6364_39fa_92c6_7bc7e45998b3: """"
83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5 -[#green,bold]-> 2a6da7a3_6e0b_39f9_bf7d_98951132dbf5: """"
83ba4b9f_aab5_33b4_b2a5_a70fb981d7c5 -[#green,bold]-> 5ceb7c5b_7217_31b7_a9ef_b950b49e3825: """"
5ceb7c5b_7217_31b7_a9ef_b950b49e3825 -[#blue,bold]-> 9ef9c674_5db9_353c_a86b_4964c674d93e: """"
5ceb7c5b_7217_31b7_a9ef_b950b49e3825 -[#blue,bold]-> 85be0a2f_1c4c_3406_9509_29cab81da58d: """"
9ef9c674_5db9_353c_a86b_4964c674d93e -[#green,bold]-> ff0b7c6b_f8f1_39d2_9f4b_06a63590be2e: """"
ba010890_f489_3b9d_849d_b5ed8613f322 -[#blue,bold]-> ffcc46d6_bfee_3887_9c22_0ffeb24a4da4: """"
ba010890_f489_3b9d_849d_b5ed8613f322 -[#blue,bold]-> 92652010_5e3e_3c9b_af7e_7f0729f6e59c: """"
ff0b7c6b_f8f1_39d2_9f4b_06a63590be2e -[#green,bold]-> ba010890_f489_3b9d_849d_b5ed8613f322: """"
85be0a2f_1c4c_3406_9509_29cab81da58d -[#green,bold]-> c3c041ce_4092_3d2d_a1b1_81aea8494a13: """"
ffcc46d6_bfee_3887_9c22_0ffeb24a4da4 -[#green,bold]-> f3b37ff7_5b20_3fee_8919_ab54d3ec16d6: """"
3b382f0e_fb23_3d1c_b2b0_270e0c663a34 -[#green,bold]-> 6f41f7ea_2d29_3c63_83ac_e1f0b6973755: """"
f3b37ff7_5b20_3fee_8919_ab54d3ec16d6 -[#green,bold]-> 3b382f0e_fb23_3d1c_b2b0_270e0c663a34: """"
c3c041ce_4092_3d2d_a1b1_81aea8494a13 -[#green,bold]-> 3b382f0e_fb23_3d1c_b2b0_270e0c663a34: """"
92652010_5e3e_3c9b_af7e_7f0729f6e59c -[#green,bold]-> 015e833e_1e00_348d_a022_63208ca5e5ab: """"
6f41f7ea_2d29_3c63_83ac_e1f0b6973755 -[#green,bold]-> 92652010_5e3e_3c9b_af7e_7f0729f6e59c: """"
6f41f7ea_2d29_3c63_83ac_e1f0b6973755 -[#green,bold]-> 0278c0c6_b50a_37f1_8eea_a5a3011a5726: """"
47dcd61e_50b6_3385_9876_8299f8832dd5 -[#green,bold]-> 3a9cbd11_e8c3_3a61_a0e0_3f21ed74f87f: """"
015e833e_1e00_348d_a022_63208ca5e5ab -[#green,bold]-> 47dcd61e_50b6_3385_9876_8299f8832dd5: """"
5d8e9ede_1dfd_3607_955f_0bd30a89641d -[#green,bold]-> b1e31925_64fe_3ac5_8eb8_e732a3f2768b: """"
3a9cbd11_e8c3_3a61_a0e0_3f21ed74f87f -[#green,bold]-> 5d8e9ede_1dfd_3607_955f_0bd30a89641d: """"
8bc4c627_efa9_3919_99a9_8bf6ddefc21a -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 8bc4c627_efa9_3919_99a9_8bf6ddefc21a: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> f076ad35_a888_32cf_9a3c_b535059a8d3a: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 2d272822_bf7e_334e_a4c6_456d313f8384: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> abd7f91f_d0d9_348d_9f1a_52f8e291d8f3: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 5e3f204b_0757_36dc_ac56_5b76ac8e195b: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 6e036d75_905b_362d_a06f_628ea611c2d8: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 51257919_e33b_3ff2_bdcb_b85d3130c087: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> af1a8a50_a5e5_3006_beeb_9b955b66b2cf: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> b1f1c8c1_501f_3404_93f4_2bef98f5748f: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 6b7e7f7f_99ac_3912_bec7_e1dee2542622: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> dbaa6297_724c_3ea7_85b0_525438c9383f: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> 5f411b12_98e1_34a4_879c_a4089c094e48: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> ad80e0c6_6221_38e7_8b2f_a101aed24e2b: """"
b1e31925_64fe_3ac5_8eb8_e732a3f2768b -[#green,bold]-> e7cfcf29_56fa_3348_99e4_ac9e7dac172c: """"
f076ad35_a888_32cf_9a3c_b535059a8d3a -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
2d272822_bf7e_334e_a4c6_456d313f8384 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
abd7f91f_d0d9_348d_9f1a_52f8e291d8f3 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
5e3f204b_0757_36dc_ac56_5b76ac8e195b -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
6e036d75_905b_362d_a06f_628ea611c2d8 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
0278c0c6_b50a_37f1_8eea_a5a3011a5726 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
51257919_e33b_3ff2_bdcb_b85d3130c087 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
af1a8a50_a5e5_3006_beeb_9b955b66b2cf -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
b1f1c8c1_501f_3404_93f4_2bef98f5748f -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
6b7e7f7f_99ac_3912_bec7_e1dee2542622 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
dbaa6297_724c_3ea7_85b0_525438c9383f -[#blue,bold]-> 5f411b12_98e1_34a4_879c_a4089c094e48: """"
dbaa6297_724c_3ea7_85b0_525438c9383f -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
5f411b12_98e1_34a4_879c_a4089c094e48 -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
ad80e0c6_6221_38e7_8b2f_a101aed24e2b -[#blue,bold]-> bdaadb93_ca24_326c_b1ef_1a9557bb6363: """"
bdaadb93_ca24_326c_b1ef_1a9557bb6363 -[#green,bold]-> 957eac3b_a7ea_361c_a99f_b7e373c47fa3: """"
957eac3b_a7ea_361c_a99f_b7e373c47fa3 -[#green,bold]-> 1d08522e_14ab_3f7d_a8ab_34d9232d09b7: """"
e7cfcf29_56fa_3348_99e4_ac9e7dac172c -[#blue,bold]-> d9922ad2_efda_395a_9dd3_c7c99f224691: """"
e7cfcf29_56fa_3348_99e4_ac9e7dac172c -[#blue,bold]-> a8213450_042d_3078_87ed_5b874a0c6d7d: """"
a8213450_042d_3078_87ed_5b874a0c6d7d -[#red,dashed]-> 9d03f7c6_7cde_3a86_b9dc_01734cec64bc: """"
a8213450_042d_3078_87ed_5b874a0c6d7d -[#green,bold]-> edca5590_08f4_3e30_bf54_ac14ee69b6b1: """"
9d03f7c6_7cde_3a86_b9dc_01734cec64bc -[#red,dashed]-> afb47f0c_2ba4_3631_b2db_2a10228588e8: """"
6f15db92_c27c_35a5_93e2_135cd2c1ba2d -[#green,bold]-> e904599d_fe90_3144_804d_29fa8627712d: """"
edca5590_08f4_3e30_bf54_ac14ee69b6b1 -[#green,bold]-> 6f15db92_c27c_35a5_93e2_135cd2c1ba2d: """"
e41a5529_e4b9_3c8e_87fd_efdad3f0cbe9 -[#green,bold]-> d0130f1c_e637_375d_a6ad_dbf0fe9268e3: """"
e904599d_fe90_3144_804d_29fa8627712d -[#green,bold]-> e41a5529_e4b9_3c8e_87fd_efdad3f0cbe9: """"
a49dd29e_b1dd_371a_9e5f_8402170be837 -[#green,bold]-> 28f6da27_de28_3a53_a2ff_e3765fddce30: """"
d0130f1c_e637_375d_a6ad_dbf0fe9268e3 -[#green,bold]-> a49dd29e_b1dd_371a_9e5f_8402170be837: """"
28f6da27_de28_3a53_a2ff_e3765fddce30 -[#green,bold]-> 61035216_96c8_3684_af70_c74e922cfb7f: """"
@enduml