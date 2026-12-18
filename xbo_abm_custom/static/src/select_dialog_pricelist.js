/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { SelectCreateDialog } from "@web/views/view_dialogs/select_create_dialog";
import { useService } from "@web/core/utils/hooks";

patch(SelectCreateDialog.prototype, {
    setup() {
        super.setup();
        // Services needed to call the server and show a message
        this.orm = useService("orm");
        this.notification = useService("notification");
    },

    // Show the button only for products opened from a pricelist
    get showRemoveFromPricelist() {
        return this.props.resModel === "product.template"
            && !!(this.props.context && this.props.context.discount_pricelist_id);
    },

    async onRemoveFromPricelist() {
        // IDs of the products ticked in the dialog
        const resIds = this.state.resIds || [];
        if (!resIds.length) {
            this.notification.add("Please select products first.", { type: "warning" });
            return;
        }
        // Call the python method with the same context (pricelist id)
        const count = await this.orm.call(
            "product.template",
            "action_remove_from_pricelist",
            [resIds],
            { context: this.props.context }
        );
        this.notification.add(`${count} pricelist rule(s) removed.`, { type: "success" });
        // Close so that reopening shows fresh data
        this.props.close();
    },
});