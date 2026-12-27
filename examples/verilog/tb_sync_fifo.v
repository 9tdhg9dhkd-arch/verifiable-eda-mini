`timescale 1ns/1ps
module tb_sync_fifo;
    reg clk = 0, rst_n = 0, wr_en = 0, rd_en = 0;
    reg [7:0] wr_data = 0;
    wire [7:0] rd_data;
    wire full, empty;
    integer i;

    sync_fifo #(.DATA_W(8), .ADDR_W(3)) dut (
        .clk(clk), .rst_n(rst_n),
        .wr_en(wr_en), .wr_data(wr_data),
        .rd_en(rd_en), .rd_data(rd_data),
        .full(full), .empty(empty)
    );
    always #5 clk = ~clk;

    initial begin
        #12 rst_n = 1;
        if (!empty) begin $display("FAIL: not empty after reset"); $finish; end

        // Fill all 8 entries
        for (i = 0; i < 8; i = i + 1) begin
            wr_en = 1; wr_data = 8'hA0 + i[7:0];
            @(posedge clk);
        end
        wr_en = 0; #1;
        if (!full) begin $display("FAIL: expected full after 8 writes"); $finish; end

        // Read back and verify ordering
        for (i = 0; i < 8; i = i + 1) begin
            rd_en = 1;
            @(posedge clk);
            #1;
            if (rd_data !== (8'hA0 + i[7:0])) begin
                $display("FAIL: idx=%0d got=%0h expected=%0h", i, rd_data, 8'hA0 + i[7:0]);
                $finish;
            end
        end
        rd_en = 0; #1;
        if (!empty) begin $display("FAIL: expected empty after 8 reads"); $finish; end
        $display("PASS: sync_fifo testbench succeeded");
        $finish;
    end
endmodule
