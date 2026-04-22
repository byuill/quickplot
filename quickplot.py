import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import netCDF4 as nc
import xarray as xr
import xugrid as xu
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import os
import glob

class QuickPlotApp:
    def __init__(self, root):
        self.root = root
        self.root.title("QuickPlot - Python (Deltares Edition)")
        self.root.geometry("1100x750")

        self.dataset = None
        self.variables = {}
        self.current_var = None

        self._create_widgets()

    def _create_widgets(self):
        # Top Frame for File Selection
        self.file_frame = ttk.Frame(self.root, padding="10")
        self.file_frame.pack(side=tk.TOP, fill=tk.X)

        self.btn_open = ttk.Button(self.file_frame, text="Open File(s)...", command=self.open_file)
        self.btn_open.pack(side=tk.LEFT, padx=5)

        self.lbl_filename = ttk.Label(self.file_frame, text="No file selected")
        self.lbl_filename.pack(side=tk.LEFT, padx=5)

        # Main PanedWindow
        self.paned_window = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned_window.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Left Frame for Variable and Dimension Selection
        self.left_frame = ttk.Frame(self.paned_window, width=350)
        self.paned_window.add(self.left_frame, weight=1)

        # Variable Listbox
        self.var_label = ttk.Label(self.left_frame, text="Variables:")
        self.var_label.pack(side=tk.TOP, anchor=tk.W)

        self.var_listbox = tk.Listbox(self.left_frame, exportselection=False)
        self.var_listbox.pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=5)
        self.var_listbox.bind('<<ListboxSelect>>', self.on_var_select)

        # Dimension Frame
        self.dim_label = ttk.Label(self.left_frame, text="Dimensions/Slicing:")
        self.dim_label.pack(side=tk.TOP, anchor=tk.W, pady=(10, 0))

        self.dim_frame = ttk.Frame(self.left_frame)
        self.dim_frame.pack(side=tk.TOP, fill=tk.X, pady=5)

        # Plot Controls
        self.btn_plot = ttk.Button(self.left_frame, text="QuickPlot", command=self.plot_data)
        self.btn_plot.pack(side=tk.BOTTOM, pady=10, fill=tk.X)

        # Right Frame for Matplotlib Plot
        self.right_frame = ttk.Frame(self.paned_window)
        self.paned_window.add(self.right_frame, weight=3)

        self.figure, self.ax = plt.subplots(figsize=(7, 6))
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.right_frame)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.dim_vars = {}

    def open_file(self):
        filepaths = filedialog.askopenfilenames(
            title="Select Data File(s)",
            filetypes=(("NetCDF files", "*.nc"), ("All files", "*.*"))
        )
        if filepaths:
            self.load_file(list(filepaths))

    def load_file(self, filepaths):
        try:
            if self.dataset is not None:
                 if hasattr(self.dataset, 'close'):
                      self.dataset.close()

            if len(filepaths) == 1:
                fp = filepaths[0]
                # Check if it looks like a partition file e.g. foo_0000_map.nc
                match = re.search(r'_\d{4}_.*\.nc$', fp)
                if match:
                    base = fp[:match.start()]
                    suffix = fp[match.start()+5:]
                    pattern = f"{base}_*_{suffix}"
                    # Find all matching files
                    all_files = glob.glob(pattern)
                    if len(all_files) > 1:
                         answer = messagebox.askyesno("Multiple partitions found", f"Found {len(all_files)} partition files matching this pattern. Open all as a single dataset?")
                         if answer:
                             filepaths = all_files

            if len(filepaths) > 1:
                 # Load unstructured grid with xugrid
                 self.dataset = xu.open_mfdataset(filepaths, engine="netcdf4")
                 self.lbl_filename.config(text=f"Multiple files ({len(filepaths)})")
            else:
                 # Try loading as UGRID first
                 try:
                     self.dataset = xu.open_dataset(filepaths[0], engine="netcdf4")
                 except Exception:
                     # Fallback to standard xarray
                     self.dataset = xr.open_dataset(filepaths[0], engine="netcdf4")
                 self.lbl_filename.config(text=os.path.basename(filepaths[0]))

            self.variables = self.dataset.variables

            self.var_listbox.delete(0, tk.END)
            for var_name in self.variables.keys():
                self.var_listbox.insert(tk.END, var_name)

            for widget in self.dim_frame.winfo_children():
                widget.destroy()
            self.dim_vars.clear()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to open file: {e}")

    def on_var_select(self, event):
        selection = self.var_listbox.curselection()
        if not selection:
            return

        var_name = self.var_listbox.get(selection[0])
        self.current_var = self.variables[var_name]

        for widget in self.dim_frame.winfo_children():
            widget.destroy()
        self.dim_vars.clear()

        dims = self.current_var.dims
        shape = self.current_var.shape

        for i, (dim_name, dim_len) in enumerate(zip(dims, shape)):
            frame = ttk.Frame(self.dim_frame)
            frame.pack(side=tk.TOP, fill=tk.X, pady=2)

            lbl = ttk.Label(frame, text=f"{dim_name} (0-{dim_len-1}):", width=18)
            lbl.pack(side=tk.LEFT)

            val_var = tk.StringVar(value="all")
            if 'time' in dim_name.lower() or 'layer' in dim_name.lower() or 'z' in dim_name.lower():
                if dim_len > 1:
                    val_var.set("0")

            self.dim_vars[dim_name] = val_var

            entry = ttk.Entry(frame, textvariable=val_var, width=10)
            entry.pack(side=tk.LEFT, padx=5)

    def plot_data(self):
        if self.current_var is None:
            messagebox.showwarning("Warning", "No variable selected.")
            return

        try:
            selection_dict = {}
            dims = self.current_var.dims

            for dim_name in dims:
                val = self.dim_vars[dim_name].get()
                if val.lower() != 'all' and val != ':':
                    try:
                        idx = int(val)
                        selection_dict[dim_name] = idx
                    except ValueError:
                        messagebox.showerror("Error", f"Invalid slice for {dim_name}. Use an integer or 'all'.")
                        return

            # Apply selection to the full data array (works for both xr.DataArray and xu.UgridDataArray)
            data_slice = self.current_var.isel(**selection_dict)

            # Squeeze out remaining singleton dimensions
            data_slice = data_slice.squeeze()

            self.figure.clf()
            self.ax = self.figure.add_subplot(111)

            title = getattr(self.current_var, 'long_name', self.current_var.name)
            units = getattr(self.current_var, 'units', '')
            if units:
                title += f" [{units}]"

            if data_slice.ndim == 1:
                 # Check if this is 1D spatial unstructured data or a simple timeseries
                 if isinstance(data_slice, xu.UgridDataArray):
                      # Plot the 1D UGRID data (e.g. 1D network)
                      data_slice.ugrid.plot(ax=self.ax)
                      self.ax.set_aspect("equal", "datalim")
                 else:
                      # Simple line plot
                      data_slice.plot.line(ax=self.ax)
                 self.ax.set_title(title)

            elif data_slice.ndim == 2:
                 if isinstance(data_slice, xu.UgridDataArray):
                      # UGRID plotting handles everything!
                      data_slice.ugrid.plot(ax=self.ax, cmap='jet')
                      self.ax.set_aspect('equal', 'datalim')
                 else:
                      # Regular 2D mesh grid
                      data_slice.plot.pcolormesh(ax=self.ax, cmap='jet')
                      self.ax.set_aspect('equal', 'datalim')

                 self.ax.set_title(title)

            else:
                messagebox.showwarning("Warning", f"Cannot plot data with {data_slice.ndim} dimensions.")
                return

            self.canvas.draw()

        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error", f"Failed to plot data: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = QuickPlotApp(root)
    root.mainloop()
