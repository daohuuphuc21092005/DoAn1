# ADR 0006: Qwen3-4B viết câu trả lời, chép câu nguồn trước rồi mới diễn đạt

Ngày 29/12/2026, đo lại trên kho đầy đủ ngày 30/12/2026. Trạng thái: đang dùng. Prompt và các giới hạn là tạm thời cho tới khi có reranker và đo trên bộ dev đã có người duyệt.

## Bối cảnh

FR-12 yêu cầu trích dẫn gần từng nhận định và mọi trích dẫn trỏ tới đoạn có thật mà người hỏi được xem. Nhóm đã chốt Qwen3-4B-Instruct-2507 chạy cục bộ (NFR-08). Máy phát triển có 6 nhân CPU, 16 GB RAM, GPU không đáng tin nên mô hình chỉ chạy CPU.

## Quyết định

**Mô hình và phần chạy.** `Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf` của `bartowski`, revision `ae44f08e1392f39c0e474af10c3ff8355c8b6688`, SHA-256 `2fde00ce69dd4899c70d020845e2638353015bba0fdf161b3eb965f2bca4464e`. llama.cpp b13043 bản CPU. `python -m generation.serve` kiểm tra mã SHA-256 trước khi chạy, ngữ cảnh 4.096 token, 6 luồng, viết từng câu một. Nhiệt độ 0, seed 42.

**Đưa cho mô hình 4 đoạn đầu**, tối đa 2.200 token, trong 8 đoạn hiển thị. Đọc prompt chiếm phần lớn thời gian chờ. Trên 48 câu của ADR 0002 với kho đầy đủ, 4 đoạn đầu chứa đúng tài liệu ở 38 câu, 8 đoạn ở 43 câu.

**Tên mục được đưa vào từng dòng của bảng** (`generation/rows.py`). Chữ trích từ bảng chỉ còn các dòng rời như "+ Thuộc danh mục ISI Bài 750", không cho biết đó là công bố, phản biện hay biên tập. Mô hình và người đọc thấy "+ Công bố các bài báo trên tạp chí khoa học quốc tế: Thuộc danh mục ISI Bài 750". Bảng sang trang thì các dòng đầu trang lấy tên mục còn dở ở cuối trang trước, có ghi "(mục ở trang trước)". Chữ thêm vào đều lấy từ tài liệu đó; kho và chỉ mục không đổi.

**Câu trả lời theo khuôn cố định**, ép bằng ngữ pháp GBNF nên mô hình không viết được dạng khác hay mã nguồn không tồn tại:

```
- [S1] "câu chép nguyên văn từ nguồn" => ý trả lời bằng tiếng Việt
ĐỦ   (hoặc  THIẾU: phần chưa có trong nguồn)
```

hoặc chỉ một chữ `KHÔNG`. Tối đa 4 ý. Prompt có một ví dụ tự soạn, ngoài phạm vi các văn bản quy định. Câu chép không được chứa dấu ngoặc kép cong: mô hình từng đóng câu bằng ” rồi viết tiếp cho tới khi hết số token.

**Code kiểm tra từng dòng trước khi hiển thị** (`generation/citations.py`, `generation/answer.py`):

- Câu chép phải có thật trong đoạn được dẫn, khớp ít nhất 80% số từ quanh một chỗ. Mô hình được lược chữ ở giữa bằng "..." nếu phần nào cũng có thật và dài từ 4 chữ. Mô hình ghi nhầm mã nguồn thì dẫn tới đoạn thật sự có câu đó.
- Người đọc thấy **trọn câu hoặc trọn gạch đầu dòng** chứa phần mô hình chép, bằng chữ của tài liệu. Mô hình hay bỏ mất điều kiện đứng trước ("Nhóm tác giả trên 03 người:"), nên chỉ hiện phần nó chép thì không ai thấy là nhầm dòng.
- Mọi con số trong ý phải có trong câu chép, hoặc có cả trong câu hỏi lẫn đoạn nguồn.
- Câu hỏi và câu nguồn nêu cùng một số với cùng đơn vị thì phải cùng trường hợp: câu về nhóm "trên 03 người" không trả lời được câu hỏi về nhóm có đúng 03 người.
- Đơn vị phải đúng như câu nguồn. Bảng ghi "Quyền 500", tức mỗi quyển được 500 giờ, thì ý viết "500 quyền" bị loại. Ý viết "10 giờ cho mỗi tín chỉ" mà câu nguồn là "Đề tài 10" cũng bị loại, vì đó là dòng khác.
- Dòng của bảng phải thuộc đúng mục (thêm ngày 30/12/2026). Hỏi giờ *phản biện* bài báo Scopus mà mô hình lấy dòng "Công bố các bài báo…: Thuộc danh mục Scopus, ESCI Bài 500" thì ý bị loại. Chỉ loại khi lệch cả hai chiều: việc nêu ở đầu ý không có trong dòng nguồn, tên mục của dòng đó không có trong ý lẫn câu hỏi. Chạy lại trên 145 ý đã lưu thì loại đúng 2 ý, cả hai đều sai.
- Cấp phải đúng cấp được hỏi (thêm ngày 30/12/2026). Hỏi đề tài cấp Nhà nước mà câu nguồn ghi "cấp Bộ, Tỉnh, Thành phố" thì ý bị loại; câu nguồn không nêu cấp nào thì không so được. Chạy lại trên 151 ý đã lưu thì loại đúng 3 ý, cả ba đều sai.
- Người hỏi vẫn còn quyền xem đoạn đó; kiểm tra lại lần nữa ở cuối.

Ý nào không đạt thì bỏ và trạng thái không còn là `SUFFICIENT`. Trạng thái do code suy ra từ các dòng còn lại, không lấy thẳng lời mô hình.

**Mô hình lỗi, quá giờ hay quá bận** thì vẫn trả danh sách nguồn (NFR-06). Người hỏi bấm dừng hoặc rời trang thì mô hình ngừng ngay.

**Máy chủ mô hình chỉ nghe `127.0.0.1`** và không cho trang web khác gọi (`--cors-origins localhost`; mặc định của llama-server là cho tất cả). Backend từ chối địa chỉ mô hình nằm ngoài máy.

## Vì sao phải chép câu trước

Bản prompt đầu chỉ yêu cầu ghi mã nguồn sau mỗi ý. Hỏi "Nhóm tác giả có 03 người thì chủ trì chính được hưởng bao nhiêu giờ chuẩn?" thì mô hình viết cả 1/3 (mức của nhóm **trên** 03 người) lẫn 1/2 (đúng), và báo đủ căn cứ. Mọi con số đều có trong nguồn nên không phép kiểm tra nào bắt được. Có câu chép thì code đối chiếu được từng chữ và người đọc thấy ngay căn cứ.

Chép câu trước **không** bảo đảm mô hình chọn đúng dòng. Trên kho 1.005 tài liệu, với câu hỏi này nó trả lời 1/3 ở mọi cách viết prompt đã thử, nên code loại ý đó và chỉ đưa nguồn. Trên kho đầy đủ, các đoạn đi kèm khác đi và nó trả lời đúng 1/2. Kết quả của một câu có thể đổi theo kho.

## Số đo

Câu hỏi do AI viết, câu trả lời do AI đọc và đối chiếu với đoạn nguồn; chưa có người chấm. Đây không phải kết quả trên bộ dev.

### Trên kho đầy đủ 3.557 tài liệu

Chạy ngày 30/12/2026, chế độ `hybrid`, 91 câu, bản `tra-loi-6`. Phần lớn các câu này đã dùng để tìm lỗi ở các bản trước.

| Nhóm câu | Kết quả |
|---|---|
| 26 câu về bảng giờ chuẩn | 13 câu đúng. 10 câu báo thiếu căn cứ. 1 câu nêu một dòng khác và báo còn thiếu phần được hỏi. 2 câu sai mà báo đủ căn cứ, đều lấy dòng cấp Bộ cho câu hỏi về cấp Quốc gia, cấp Nhà nước |
| 10 câu về quy định | 8 câu đúng. 1 câu đúng tên phòng nhưng dẫn trang khác với trang quy định điều đó. 1 câu báo thiếu căn cứ |
| 23 câu về bài báo có trong kho | 12 câu đúng và trúng ý. 4 câu nói quá nguồn hoặc chỉ đúng một phần. 4 câu trích dẫn thật nhưng không trả lời điều được hỏi. 3 câu báo thiếu căn cứ |
| 8 câu gần lĩnh vực mà kho không có đáp án | 5 câu báo thiếu căn cứ. 3 câu vẫn trả lời, ví dụ hỏi thi bằng lái gồm những phần nào thì liệt kê các môn học |
| 24 câu ngoài lĩnh vực | cả 24 câu báo thiếu căn cứ: 18 câu dừng ở bộ lọc phạm vi, 6 câu do mô hình |

Hai câu sai về cấp dẫn tới bước kiểm tra cấp của `tra-loi-7`. Chạy lại bước này trên câu trả lời đã lưu thì cả hai ý bị loại và 13 câu đúng giữ nguyên. Hỏi lại hai câu đó trên web thì cả hai báo thiếu căn cứ; chưa hỏi lại cả 91 câu bằng `tra-loi-7`.

So với kho 1.005 tài liệu, nhóm câu gần lĩnh vực kém đi: kho nhiều bài hơn nên hay có đoạn nói về chủ đề gần giống, và mô hình lấy đoạn đó để trả lời.

**Thời gian** của 72 lượt gọi mô hình: trung vị 52 giây, p90 74 giây, lâu nhất 96 giây. **Bộ nhớ:** mô hình 3,1 GB RAM, web 3,0 GB (đỉnh 3,6 GB), máy còn trống 1,1–1,5 GB.

### Trên kho 1.005 tài liệu

**Câu chưa dùng để chỉnh prompt hay code**, chạy ngày 29/12/2026 với `tra-loi-4`:

| Nhóm câu | Kết quả |
|---|---|
| 10 câu về bảng giờ chuẩn, soạn sau cùng | 5 câu đúng. 4 câu báo thiếu căn cứ, trong đó 2 câu do tìm kiếm chưa đưa đúng trang vào 4 đoạn đầu. 1 câu lấy nhầm dòng: 10 giờ mỗi đề tài thay vì 20 giờ mỗi tín chỉ; bước kiểm tra đơn vị thêm vào sau đó loại được ý này |
| 23 câu về bài báo có trong kho | 10 câu đúng và trúng ý. 5 câu nói quá nguồn hoặc chỉ đúng một phần. 5 câu trích dẫn thật nhưng không trả lời điều được hỏi, ví dụ hỏi gió cần thổi bao nhiêu thì đáp "vận tốc tới hạn". 3 câu báo thiếu căn cứ dù kho có tài liệu |
| 11 câu kho không trả lời được | 10 câu báo thiếu căn cứ (3 câu dừng ở bộ lọc phạm vi, 7 câu do mô hình). 1 câu sai: hỏi "Máy tính nào phù hợp để học lập trình?" thì lấy cấu hình máy trong một bài báo |

**Câu đã dùng để tìm lỗi**, chạy với bản cuối `tra-loi-5`, nên kết quả đẹp hơn thực tế:

| Nhóm câu | Kết quả |
|---|---|
| 8 câu về bảng, dùng để chọn cách viết prompt | 7 câu đúng, 1 câu báo thiếu căn cứ |
| 8 câu về bảng, dùng để tìm lỗi | 5 câu đúng. 1 câu có ý sai đơn vị nên bị loại, chỉ hiện nguồn. 1 câu nêu một dòng khác và báo còn thiếu phần được hỏi. 1 câu báo thiếu căn cứ vì tìm kiếm chưa đưa đúng trang vào 4 đoạn đầu |
| 10 câu về quy định | 6 câu đúng. 1 câu đúng con số nhưng dẫn từ mục bên cạnh, 1 câu nói quá nguồn. 2 câu có ý bị bước kiểm tra loại nên chỉ hiện nguồn, nguồn đầu tiên có đáp án |
| 10 câu gần lĩnh vực mà kho không có đáp án | cả 10 câu báo thiếu căn cứ |

**Thời gian** của 73 lượt gọi mô hình trên kho 1.005 tài liệu, khi máy còn đang tạo vector: trung vị 74 giây, p90 97 giây, lâu nhất 152 giây. Máy rảnh thì đọc prompt 40–68 token/s, viết 11,7 token/s. Ý đầu tiên hiện ra ngay khi viết xong, không chờ cả câu trả lời.

**Bộ nhớ** của máy chủ mô hình: 3,0 GB RAM. Để mặc định thì llama.cpp vừa ánh xạ tệp vừa giữ bản đã xếp lại cho CPU, đỉnh 4,8 GB; `--load-mode none` bỏ phần trùng. Trên hai câu thử, chữ viết ra giống hệt và tốc độ tương đương.

## Đã thử, không dùng

| Cách đã thử | Kết quả |
|---|---|
| Chỉ thêm vào prompt: chép cả điều kiện, các trường hợp gần giống là khác nhau | 6/8 câu về bảng, bằng bản cũ |
| Ngữ pháp chỉ cho chép đúng chữ của nguồn, từ đầu câu hoặc đầu dòng | 5/8 |
| Chỉ thêm một ví dụ mẫu | 6/8 |
| **Ví dụ mẫu, quy tắc về điều kiện và tên mục trong từng dòng (đang dùng)** | **7/8** |
| Hỏi lại mô hình từng ý: câu trích có trả lời đúng câu hỏi không | Trên 21 câu về bảng, giữ được 18 ý đúng nhưng chỉ chặn 12 trong 21 dòng sai. Với bài báo, chấp nhận cả 9 ý sai hoặc mơ hồ. Không đáng thời gian chờ thêm |

8 câu ở bốn dòng đầu là các câu dùng để chọn, nên con số này cao hơn thực tế.

## Hệ quả và giới hạn

- **Trích dẫn đúng không có nghĩa là câu trả lời đúng.** Code kiểm tra được câu chép, con số, trường hợp, mục và cấp trong bảng, hai kiểu sai đơn vị hay gặp và quyền; không kiểm tra được đơn vị sai kiểu khác, phủ định, hay ý có trả lời đúng câu hỏi không. Người đọc phải xem câu trích và trang nguồn.
- **Bảng nhiều cấp vẫn dễ sai.** Chỉ tên mục gần nhất được thêm vào dòng, và chỉ với các dòng có gạch đầu dòng. Dòng không nói được mình thuộc "cấp Bộ" hay "cấp Nhà nước" khi cấp đó nằm ở mục lớn hơn. Muốn hết lỗi này phải trích bảng theo ô, hàng, cột thay vì theo dòng chữ.
- Con số của bản scan do máy đọc nên có thể sai ngay trong nguồn (ADR 0003: 77/80 ô đúng). Trang nguồn là chỗ đối chiếu cuối cùng.
- Nguồn đúng không nằm trong 4 đoạn đầu thì mô hình không thấy. Reranker (tuần 6) là chỗ để cải thiện.
- Tối đa 4 ý mỗi câu trả lời; danh sách dài hơn bị cắt và có ghi chú.
- Mỗi câu hỏi độc lập, chưa nhớ câu trước. Chưa có trạng thái `CONFLICTING` và `NEEDS_CLARIFICATION`.
- Đổi mô hình, prompt hay cách kiểm tra thì tăng `PROMPT_VERSION` và đo lại bằng `python -m evaluation.answers`.
