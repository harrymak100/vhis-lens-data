# VHIS Lens · 香港自願醫保公開費率
資料來自香港特別行政區政府醫務衞生局。[標準保費](https://data.gov.hk/tc-data/dataset/hk-hhb-hhbvhis-vhis-standard-premium)及[認可計劃清冊](https://data.gov.hk/tc-data/dataset/hk-hhb-hhbvhis-vhis-certified-plan)。按政府開放資料使用條款註明來源。此為獨立整理，並非政府發布或認可的分析。

- 每日香港時間 06:37 排程，實際啟動可能延遲。只用 Python 標準庫。監察三份公開檔案，校驗 ZIP、認可編號、費率及涵蓋範圍。來源異常即中止，保留上一個成功版本。
- status.json 記錄香港核對日、來源及摘要。market.json.gz 內 current 為最新表，days 儲存首批、變動日及每月首個成功截點。已移除編號以 null 記錄。更換認可編號按前段配對，只屬轉版候選。比較同版、同一計費條件的正數，排除待核個案。升幅範圍只計實際上升的欄位。
- annual.py 核對政府歷史檔案，annual.json.gz 用於歷年參考。歷史與現行資料不保證包括每一個變動日。缺值不當零，歷年變幅按相鄰年度最後收錄的同版同條件數字計算。A 為實際年齡，N 為下次生日年齡，R 為最接近生日年齡。不可把表列變動當成續保報價。
- 未涵蓋非自願醫保。沒有客戶、業務檔案、私人研究筆記或 API 金鑰。
