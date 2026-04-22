import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import netCDF4 as nc
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import os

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

        self.btn_open = ttk.Button(self.file_frame, text="Open File...", command=self.open_file)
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
        filepath = filedialog.askopenfilename(
            title="Select Data File",
            filetypes=(("NetCDF files", "*.nc"), ("All files", "*.*"))
        )
        if filepath:
            self.load_file(filepath)

    def load_file(self, filepath):
        try:
            if self.dataset:
                self.dataset.close()

            self.dataset = nc.Dataset(filepath, 'r')
            self.lbl_filename.config(text=os.path.basename(filepath))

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

        dims = self.current_var.dimensions
        shape = self.current_var.shape

        for i, (dim_name, dim_len) in enumerate(zip(dims, shape)):
            frame = ttk.Frame(self.dim_frame)
            frame.pack(side=tk.TOP, fill=tk.X, pady=2)

            lbl = ttk.Label(frame, text=f"{dim_name} (0-{dim_len-1}):", width=18)
            lbl.pack(side=tk.LEFT)

            val_var = tk.StringVar(value="all")
            if dim_name.lower() in ['time', 'layer', 'z'] and dim_len > 1:
                 val_var.set("0")

            self.dim_vars[dim_name] = val_var

            entry = ttk.Entry(frame, textvariable=val_var, width=10)
            entry.pack(side=tk.LEFT, padx=5)

    def _get_coordinate_data(self, dim_name):
        if dim_name in self.variables:
            return self.variables[dim_name][:]
        for candidate in [f"{dim_name}x", f"{dim_name}y", f"x_{dim_name}", f"y_{dim_name}"]:
            if candidate in self.variables:
                return self.variables[candidate][:]
        return None

    def plot_data(self):
        if self.current_var is None:
            messagebox.showwarning("Warning", "No variable selected.")
            return

        try:
            slices = []
            dims = self.current_var.dimensions
            shape = self.current_var.shape

            plot_dims = []

            for dim_name in dims:
                val = self.dim_vars[dim_name].get()
                if val.lower() == 'all' or val == ':':
                    slices.append(slice(None))
                    plot_dims.append(dim_name)
                else:
                    try:
                        idx = int(val)
                        slices.append(idx)
                    except ValueError:
                        messagebox.showerror("Error", f"Invalid slice for {dim_name}. Use an integer or 'all'.")
                        return

            data_slice = self.current_var[tuple(slices)]
            data_slice = np.squeeze(data_slice)

            self.figure.clf()
            self.ax = self.figure.add_subplot(111)

            title = getattr(self.current_var, 'long_name', self.current_var.name)
            units = getattr(self.current_var, 'units', '')
            if units:
                title += f" [{units}]"

            if data_slice.ndim == 1:
                if not plot_dims:
                    self.ax.plot(data_slice)
                else:
                    x_data = self._get_coordinate_data(plot_dims[0])
                    if x_data is not None and len(x_data) == len(data_slice):
                        self.ax.plot(x_data, data_slice)
                        self.ax.set_xlabel(plot_dims[0])
                    else:
                        self.ax.plot(data_slice)
                        self.ax.set_xlabel(plot_dims[0])

                self.ax.set_title(title)
                self.ax.set_ylabel(units)

            elif data_slice.ndim == 2:
                x_dim, y_dim = plot_dims[-1], plot_dims[-2]

                coord_attrs = getattr(self.current_var, 'coordinates', '').split()
                x_coord_data = None
                y_coord_data = None

                if len(coord_attrs) >= 2:
                    lon_var = coord_attrs[0]
                    lat_var = coord_attrs[1]
                    if lon_var in self.variables and lat_var in self.variables:
                        x_coord_data = self.variables[lon_var][:]
                        y_coord_data = self.variables[lat_var][:]

                if x_coord_data is None and y_coord_data is None:
                    x_coord_data = self._get_coordinate_data(x_dim)
                    y_coord_data = self._get_coordinate_data(y_dim)

                if x_coord_data is not None and y_coord_data is not None:
                     if x_coord_data.ndim == 1 and y_coord_data.ndim == 1:
                          if len(x_coord_data) == data_slice.shape[1] and len(y_coord_data) == data_slice.shape[0]:
                              mesh = self.ax.pcolormesh(x_coord_data, y_coord_data, data_slice, shading='auto', cmap='jet')
                          else:
                              mesh = self.ax.pcolormesh(data_slice, shading='auto', cmap='jet')
                     elif x_coord_data.shape == data_slice.shape and y_coord_data.shape == data_slice.shape:
                          mesh = self.ax.pcolormesh(x_coord_data, y_coord_data, data_slice, shading='auto', cmap='jet')
                     else:
                          mesh = self.ax.pcolormesh(data_slice, shading='auto', cmap='jet')
                else:
                     mesh = self.ax.pcolormesh(data_slice, shading='auto', cmap='jet')

                self.ax.set_title(title)
                if len(self.figure.axes) > 1:
                    self.figure.delaxes(self.figure.axes[1])
                cbar = plt.colorbar(mesh, ax=self.ax)
                cbar.set_label(units)
                self.ax.set_aspect('equal', 'datalim')

            else:
                messagebox.showwarning("Warning", f"Cannot plot data with {data_slice.ndim} dimensions.")
                return

            self.canvas.draw()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to plot data: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = QuickPlotApp(root)
    root.mainloop()
